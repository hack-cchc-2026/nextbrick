"""Rutas para que la empresa cargue su histórico real (la «memoria» del producto).

  POST   /historico/precios?modo=sumar|reemplazar      multipart `archivo` (csv/xlsx, máx. 4 MB)
  POST   /historico/proveedores?modo=sumar|reemplazar  multipart `archivo` (csv/xlsx, máx. 4 MB)
  GET    /historico                                    resumen: demo vs. cargado
  DELETE /historico/cargado                            borra lo cargado (vuelve a la demo)

Los cierres de contrato (paso 11) también suman precios y contratos a la memoria, pero viven
aparte (`cierre_almacen`): `GET /historico` los resume en `cierres`, `DELETE /historico/cargado`
no los borra (se deshacen con `reiniciar` de su licitación).

Escrituras: máx. 5 por minuto por IP (429). `reiniciar` de una licitación no toca esto.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import date
from typing import Any

from fastapi import APIRouter, File, HTTPException, Request, UploadFile

from nextbrick_estudio import historico_lectura as hl
from nextbrick_estudio.cierre import resumen_cierres
from nextbrick_estudio.historico_almacen import Modo, validar_modo
from nextbrick_estudio.historico_carga import ContextoPrecios, leer_precios, leer_proveedores
from nextbrick_estudio.historico_vigente import (
    fusionar_proveedor, nuevos_cubiertos, resumen,
)
from nextbrick_estudio.limite import LimitePorIP, ip_de
from nextbrick_estudio.numeros import normalizar_texto
from nextbrick_estudio.servicio import Servicio
from nextbrick_estudio.uf_historica import UFEnFecha, uf_por_fecha_por_defecto

logger = logging.getLogger("nextbrick.estudio.historico")

MAX_ESCRITURAS_POR_MINUTO = 5


def _modo(modo: str) -> Modo:
    try:
        return validar_modo(modo)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


def _limitar(limite: LimitePorIP, request: Request) -> None:
    if not limite.permitir(ip_de(request)):
        raise HTTPException(status_code=429, headers={"Retry-After": "60"}, detail=(
            f"Demasiadas cargas de histórico desde tu conexión (máximo {limite.maximo} por "
            "minuto). Espera un minuto."))


def _leer_archivo(archivo: UploadFile | None) -> tuple[str, str, list]:
    """(nombre, extensión, hojas). Traduce los errores de validación a HTTP."""
    try:
        if archivo is None:
            raise hl.HistoricoInvalido("Falta el archivo del histórico (campo «archivo»).")
        contenido = archivo.file.read(hl.MAX_BYTES + 1)
        extension = hl.validar_archivo(archivo.filename, contenido)
        nombre = (archivo.filename or "").replace("\\", "/").rsplit("/", 1)[-1][:80]
        return nombre, extension, hl.grillas(extension, contenido)
    except hl.HistoricoMuyGrande as e:
        raise HTTPException(status_code=413, detail=str(e)) from e
    except hl.HistoricoInvalido as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except hl.HistoricoIlegible as e:
        raise HTTPException(status_code=422, detail=str(e)) from e


def _sin_filas_validas(lectura_dudosas: list[dict[str, Any]], n: int) -> HTTPException:
    return HTTPException(status_code=422, detail={
        "mensaje": "Ninguna fila se pudo cargar; no se cambió el histórico.",
        "filas_leidas": n, "filas_dudosas": lectura_dudosas})


def _guardar(accion: Callable[[], Any]) -> Any:
    try:
        return accion()
    except Exception as e:
        logger.error("No se pudo guardar el histórico", exc_info=True)
        raise HTTPException(status_code=503, detail=(
            "No se pudo guardar el histórico. Intenta de nuevo en un momento.")) from e


def _diccionario(servicio: Servicio) -> dict[str, str]:
    """Sinónimos semilla, los aprendidos y el nombre de cada partida del catálogo."""
    recursos = servicio.recursos_demo
    try:
        aprendidos = dict(servicio.repo.sinonimos_aprendidos())
    except Exception:
        logger.warning("No se pudieron leer los sinónimos aprendidos", exc_info=True)
        aprendidos = {}
    nombres = {normalizar_texto(p.nombre): c for c, p in recursos.catalogo.items()}
    return {**nombres, **recursos.diccionario, **aprendidos}


def crear_router_historico(obtener: Callable[[], Servicio],
                           limite: LimitePorIP | None = None,
                           uf_en: Callable[[date], UFEnFecha] | None = None) -> APIRouter:
    """El histórico se lee solo con código (sin modelo): son datos crudos de la empresa."""
    router = APIRouter(tags=["estudio-historico"])
    limite_escrituras = limite or LimitePorIP(maximo=MAX_ESCRITURAS_POR_MINUTO)
    uf_en = uf_en or (lambda dia: uf_por_fecha_por_defecto().uf_en(dia))

    @router.get("/historico")
    def get_historico() -> dict[str, Any]:
        servicio = obtener()
        almacen = servicio.historico
        try:
            precios, proveedores, modos = (almacen.precios(), almacen.proveedores(),
                                           almacen.modos())
        except Exception as e:
            logger.error("No se pudo leer el histórico cargado", exc_info=True)
            raise HTTPException(status_code=503, detail="No se pudo leer el histórico.") from e
        try:
            cierres = resumen_cierres(servicio)
            de_cierres = tuple(p for c in servicio.cierres.cierres() for p in c.precios)
        except Exception:
            logger.warning("No se pudieron leer los cierres de contrato", exc_info=True)
            cierres, de_cierres = None, ()
        return {**resumen(servicio.recursos_demo, servicio.recursos, precios, proveedores,
                          modos, almacen.persistencia, de_cierres), "cierres": cierres}

    @router.post("/historico/precios")
    def post_precios(request: Request, archivo: UploadFile | None = File(None),
                     modo: str = "sumar") -> dict[str, Any]:
        modo_ok = _modo(modo)
        nombre, _, hojas = _leer_archivo(archivo)
        _limitar(limite_escrituras, request)
        servicio = obtener()
        antes = servicio.recursos
        demo = servicio.recursos_demo
        ctx = ContextoPrecios(
            catalogo=demo.catalogo, diccionario=_diccionario(servicio),
            referencia=antes.historicos or demo.historicos, uf=servicio.uf,
            confianza_minima=demo.config.confianza_minima_codigo, archivo=nombre,
            uf_en=uf_en)
        try:
            lectura = leer_precios(hojas, ctx)
        except hl.HistoricoInvalido as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
        except hl.HistoricoIlegible as e:
            raise HTTPException(status_code=422, detail=str(e)) from e
        if not lectura.cargadas:
            raise _sin_filas_validas(lectura.dudosas_json(), lectura.filas_leidas)
        nuevos = _guardar(lambda: servicio.historico.guardar_precios(lectura.cargadas, modo_ok))
        despues = servicio.recursos
        return {
            "modo": modo_ok, "filas_leidas": lectura.filas_leidas,
            "filas_cargadas": len(lectura.cargadas), "precios_nuevos": nuevos,
            "filas_dudosas": lectura.dudosas_json(), "n_filas_dudosas": len(lectura.dudosas),
            "codigos_nuevos_cubiertos": nuevos_cubiertos(
                antes.historicos, despues.historicos, demo.config.min_registros_historia,
                {c: p.nombre for c, p in demo.catalogo.items()}),
            "uf_aproximada": any(p.uf_aproximada for p in lectura.cargadas),
            "uf_usada": {"valor_clp": servicio.uf.valor_clp, "fecha": servicio.uf.fecha,
                         "ficticio": servicio.uf.ficticio},
        }

    @router.post("/historico/proveedores")
    def post_proveedores(request: Request, archivo: UploadFile | None = File(None),
                         modo: str = "sumar") -> dict[str, Any]:
        modo_ok = _modo(modo)
        nombre, _, hojas = _leer_archivo(archivo)
        _limitar(limite_escrituras, request)
        servicio = obtener()
        previos = {p.rut: p for p in servicio.historico.proveedores()} if modo_ok == "sumar" \
            else {}
        conocidos = frozenset(servicio.recursos_demo.proveedores) | frozenset(previos)
        try:
            lectura = leer_proveedores(hojas, nombre, conocidos)
        except hl.HistoricoInvalido as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
        except hl.HistoricoIlegible as e:
            raise HTTPException(status_code=422, detail=str(e)) from e
        if not lectura.cargadas:
            raise _sin_filas_validas(lectura.dudosas_json(), lectura.filas_leidas)
        fusionados = tuple(fusionar_proveedor(previos.get(p.rut), p) for p in lectura.cargadas)
        _guardar(lambda: servicio.historico.guardar_proveedores(fusionados, modo_ok))
        vigentes = servicio.recursos.proveedores
        return {
            "modo": modo_ok, "filas_leidas": lectura.filas_leidas,
            "filas_cargadas": lectura.filas_leidas - len(lectura.dudosas),
            "filas_dudosas": lectura.dudosas_json(), "n_filas_dudosas": len(lectura.dudosas),
            "proveedores": [
                {"rut": p.rut, "nombre": vigentes.get(p.rut, {}).get("nombre"),
                 "contratos": len(vigentes.get(p.rut, {}).get("contratos", [])),
                 "ppc": (vigentes.get(p.rut, {}).get("ppc") or {}).get("valor"),
                 "nuevo": p.rut not in conocidos}
                for p in fusionados],
        }

    @router.delete("/historico/cargado")
    def delete_cargado(request: Request) -> dict[str, Any]:
        _limitar(limite_escrituras, request)
        precios, proveedores = _guardar(lambda: obtener().historico.borrar())
        return {"ok": True, "precios_borrados": precios, "proveedores_borrados": proveedores}

    return router

