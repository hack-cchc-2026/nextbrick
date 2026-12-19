"""Rutas del presupuesto del estudio (las monta `api.crear_router`). Ver `presupuesto`.

  GET /licitaciones/{id}/presupuesto   total, por oferente y por partida, y alertas_presupuesto
  PUT /licitaciones/{id}/presupuesto   multipart `archivo` (xlsx/csv: código o descripción y
                                       «P.U. presupuesto» en $ o UF; `autor` opcional) o JSON
                                       `[{codigo, pu_estimado_clp}]` (cabecera `X-Autor`).
                                       Reemplaza lo cargado; `[]` lo borra. Máx. 5/min/IP.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from starlette.datastructures import UploadFile

from nextbrick_estudio import auditoria, presupuesto_carga
from nextbrick_estudio import licitaciones_creadas as creadas
from nextbrick_estudio.limite import LimitePorIP, ip_de
from nextbrick_estudio.presupuesto_carga import PresupuestoInvalido
from nextbrick_estudio.servicio import NoEncontrado, Servicio
from nextbrick_estudio.subida import ArchivoMuyGrande, SubidaInvalida, validar_contenido

MAX_CARGAS_POR_MINUTO = 5
MAX_JSON_BYTES = 256 * 1024

Json = dict[str, Any]


def _no_encontrado(e: LookupError) -> HTTPException:
    return HTTPException(status_code=404, detail=str(e).strip("'"))


async def _desde_archivo(request: Request, servicio: Servicio, licitacion_id: str,
                         codigos: set[str]) -> tuple[dict[str, float], list[Json], str, str | None]:
    formulario = await request.form()
    archivo = formulario.get("archivo")
    if not isinstance(archivo, UploadFile):
        raise SubidaInvalida("Falta el archivo del presupuesto (campo «archivo»).")
    nombre = creadas.nombre_itemizado(archivo.filename)
    contenido = validar_contenido(
        nombre, creadas.validar_tamano(await archivo.read(creadas.MAX_BYTES + 1)))
    autor = formulario.get("autor")
    pus, ignoradas = presupuesto_carga.desde_archivo(
        nombre, contenido, servicio.recursos_demo, servicio.repo.sinonimos_aprendidos(),
        codigos, servicio.resultado(licitacion_id).uf.valor_clp)
    return pus, ignoradas, nombre, autor if isinstance(autor, str) else None


async def _desde_json(request: Request, codigos: set[str]) -> dict[str, float]:
    crudo = await request.body()
    if len(crudo) > MAX_JSON_BYTES:
        raise ArchivoMuyGrande("El cuerpo JSON es muy grande.")
    try:
        cuerpo = json.loads(crudo or b"null")
    except ValueError as e:
        raise SubidaInvalida("El cuerpo no es JSON válido.") from e
    return presupuesto_carga.desde_json(cuerpo, codigos)


def agregar_rutas(router: APIRouter, obtener: Callable[[], Servicio],
                  limite: LimitePorIP | None = None) -> None:
    limite_cargas = limite or LimitePorIP(maximo=MAX_CARGAS_POR_MINUTO)

    @router.get("/licitaciones/{licitacion_id}/presupuesto")
    def get_presupuesto(licitacion_id: str) -> Json:
        try:
            return obtener().presupuesto(licitacion_id)
        except NoEncontrado as e:
            raise _no_encontrado(e) from e

    @router.put("/licitaciones/{licitacion_id}/presupuesto")
    async def put_presupuesto(licitacion_id: str, request: Request) -> Json:
        servicio = obtener()
        try:
            codigos = servicio.codigos_itemizado(licitacion_id)
        except NoEncontrado as e:
            raise _no_encontrado(e) from e
        if not limite_cargas.permitir(ip_de(request)):
            raise HTTPException(status_code=429, headers={"Retry-After": "60"}, detail=(
                f"Demasiadas cargas de presupuesto desde tu conexión (máximo "
                f"{limite_cargas.maximo} por minuto). Espera un minuto."))
        es_archivo = request.headers.get("content-type", "").startswith("multipart/")
        try:
            if es_archivo:
                pus, ignoradas, archivo, del_form = await _desde_archivo(
                    request, servicio, licitacion_id, codigos)
            else:
                pus, ignoradas, archivo, del_form = await _desde_json(request, codigos), [], None, None
        except ArchivoMuyGrande as e:
            raise HTTPException(status_code=413, detail=str(e)) from e
        except SubidaInvalida as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
        except PresupuestoInvalido as e:
            raise HTTPException(status_code=422, detail=str(e)) from e
        try:
            detalle = auditoria.cargar_presupuesto(servicio, licitacion_id, pus, archivo,
                                                   auditoria.autor_de(request, del_form))
        except Exception as e:
            raise HTTPException(status_code=503, detail=(
                "No se pudo guardar el presupuesto. Intenta de nuevo en un momento.")) from e
        return {**detalle, "partidas_cargadas": len(pus), "ignoradas": ignoradas}
