"""Rutas de la ingesta de cotizaciones por correo (montadas en `/api/estudio`).

  POST /ingesta/correo                     webhook de correo entrante (formato propio,
                                           Postmark o CloudMailin «JSON Normalized»; se detecta
                                           por las claves o se fuerza con
                                           `?proveedor=propio|postmark|cloudmailin`). Exige el
                                           secreto `INGESTA_SECRETO` en la cabecera
                                           `X-Ingesta-Secreto`, como contraseña de HTTP Basic,
                                           como `Authorization: Bearer <secreto>` o en
                                           `?secreto=`. Sin la variable: 503. Clasifica el
                                           correo (cotizacion | licitacion | otro, ver
                                           `clasificacion_correo`): una licitación se crea
                                           con el itemizado adjunto (`licitacion_creada`)
                                           solo con `[NB:nueva]`, `[NB:licitacion]` o
                                           `+nueva`; si solo lo sugiere la heurística o el
                                           modelo, queda `por_clasificar` sin crear nada.
  GET  /ingesta/bandeja                    correos recibidos con su estado y motivo. Es pública:
                                           el remitente va enmascarado (`v***@dominio.cl`), el
                                           asunto recortado y de los adjuntos solo nombre, tipo
                                           y estado (nunca el cuerpo ni el contenido);
                                           `resumen` {adjuntos_cargados, partidas,
                                           hallazgos_nuevos} en los procesados (null si no);
                                           `clasificacion` {etiqueta, metodo, razon}
  POST /ingesta/bandeja/{id}/asignar       {licitacion_id, oferente}: la persona rutea un correo
                                           `sin_licitacion`, `por_clasificar` o `error` y se
                                           procesa como cotización
  POST /ingesta/bandeja/{id}/descartar     {motivo?, autor?}: la persona descarta un correo
                                           `sin_licitacion` o `error` (queda `descartado`)
"""

from __future__ import annotations

import base64
import binascii
import hmac
import logging
import os
import re
from collections.abc import Callable, Mapping
from typing import Any

from fastapi import APIRouter, Body, HTTPException, Query, Request
from pydantic import ValidationError

from nextbrick_estudio import auditoria, ingesta_correo, subida
from nextbrick_estudio.agente import FabricaMotor
from nextbrick_estudio.consultas import RedactorLLM
from nextbrick_estudio.ingesta_bandeja import Bandeja
from nextbrick_estudio.ingesta_correo import (AsignacionCorreo, Conflicto, Contexto,
                                              DescarteCorreo)
from nextbrick_estudio.interprete import Interprete
from nextbrick_estudio.limite import LimitePorIP, ip_de
from nextbrick_estudio.llm import ClienteLLM
from nextbrick_estudio.servicio import NoEncontrado, Servicio

logger = logging.getLogger("nextbrick.estudio.ingesta")

VARIABLE_SECRETO = "INGESTA_SECRETO"
CABECERA_SECRETO = "X-Ingesta-Secreto"
PARAMETRO_SECRETO = "secreto"
MAX_CORREOS_POR_MINUTO = 20
MAX_ASIGNACIONES_POR_MINUTO = 3
MAX_DESCARTES_POR_MINUTO = 20
MAX_ASUNTO_PUBLICO = 80
CAMPOS_ADJUNTO_PUBLICO = ("nombre", "tipo", "estado", "resultado")
_CORREO = re.compile(r"([^\s<>@\"']+)@([^\s<>@\"']+)")


def enmascarar_correo(remitente: str | None) -> str:
    """`Ventas <ventas@quebradaverde.cl>` -> `v***@quebradaverde.cl`. Sin correo: `***`
    (o '' si viene vacío): el nombre que acompaña al correo también es de una persona."""
    encontrado = _CORREO.search(remitente or "")
    if encontrado:
        return f"{encontrado.group(1)[0]}***@{encontrado.group(2)}"
    return "***" if (remitente or "").strip() else ""


def _recortar(texto: str | None, largo: int) -> str:
    limpio = " ".join((texto or "").split())
    return limpio if len(limpio) <= largo else limpio[:largo - 1].rstrip() + "…"


def resumen_carga(correo: Mapping[str, Any]) -> dict[str, int] | None:
    """Cuánto dejó un correo `procesado`: adjuntos cargados, partidas leídas y hallazgos
    nuevos (solo conteos: nada del remitente ni del contenido). None si no se procesó."""
    if correo.get("estado") != "procesado":
        return None
    cargados = [a for a in correo.get("adjuntos") or [] if a.get("estado") == "cargado"]
    return {"adjuntos_cargados": len(cargados),
            "partidas": sum(int(a.get("partidas_leidas") or 0) for a in cargados),
            "hallazgos_nuevos": sum(int(a.get("hallazgos_nuevos") or 0) for a in cargados)}


def vista_publica(correo: Mapping[str, Any]) -> dict[str, Any]:
    """El correo como lo ve cualquiera (la bandeja no pide secreto): mismas claves, remitente
    enmascarado, asunto recortado y adjuntos sin contenido, más `resumen` (conteos)."""
    return {**correo, "resumen": resumen_carga(correo),
            "remitente": enmascarar_correo(correo.get("remitente")),
            "asunto": _recortar(correo.get("asunto"), MAX_ASUNTO_PUBLICO),
            "adjuntos": [{c: a.get(c) for c in CAMPOS_ADJUNTO_PUBLICO}
                         for a in correo.get("adjuntos") or []]}


def _secreto_del_pedido(request: Request) -> str:
    """Cabecera propia, `Authorization` (Basic o Bearer) o `?secreto=` en la URL (CloudMailin
    gratis). El query se lee aquí y no como parámetro declarado, para que un 422 de
    validación nunca lo devuelva ni quede en el OpenAPI."""
    directo = request.headers.get(CABECERA_SECRETO)
    if directo:
        return directo
    en_url = request.query_params.get(PARAMETRO_SECRETO)
    if en_url:
        return en_url
    autorizacion = request.headers.get("authorization", "")
    if autorizacion.lower().startswith("basic "):
        try:
            usuario_clave = base64.b64decode(autorizacion[6:].strip()).decode("utf-8")
        except (binascii.Error, UnicodeDecodeError):
            return ""
        return usuario_clave.partition(":")[2]
    if autorizacion.lower().startswith("bearer "):
        return autorizacion[7:].strip()
    return ""


def verificar_secreto(request: Request) -> None:
    """503 si la ingesta no está configurada; 401 si el secreto no calza (tiempo constante)."""
    esperado = os.environ.get(VARIABLE_SECRETO, "").strip()
    if not esperado:
        raise HTTPException(status_code=503, detail="Ingesta no configurada")
    recibido = _secreto_del_pedido(request)
    if not hmac.compare_digest(recibido.encode("utf-8"), esperado.encode("utf-8")):
        raise HTTPException(status_code=401, detail="Secreto de ingesta inválido")


def _demasiados(limite: LimitePorIP, que: str) -> HTTPException:
    return HTTPException(status_code=429, headers={"Retry-After": "60"}, detail=(
        f"Demasiados {que} desde tu conexión (máximo {limite.maximo} por minuto). "
        "Espera un minuto."))


def crear_router_ingesta(obtener: Callable[[], Servicio],
                         bandeja: Callable[[], Bandeja],
                         interprete: Callable[[], Interprete | None],
                         redactor: Callable[[], RedactorLLM | None],
                         fabrica_motor: FabricaMotor,
                         limite_correos: LimitePorIP | None = None,
                         limite_asignar: LimitePorIP | None = None,
                         limite_descartar: LimitePorIP | None = None) -> APIRouter:
    router = APIRouter(tags=["ingesta"])
    correos = limite_correos or LimitePorIP(maximo=MAX_CORREOS_POR_MINUTO)
    asignaciones = limite_asignar or LimitePorIP(maximo=MAX_ASIGNACIONES_POR_MINUTO)
    descartes = limite_descartar or LimitePorIP(maximo=MAX_DESCARTES_POR_MINUTO)

    def cliente_llm() -> ClienteLLM | None:
        """El mismo proveedor del redactor: sin redactor (sin clave) no se clasifica con modelo."""
        actual = redactor()
        return actual.llm if actual is not None else None

    def contexto() -> Contexto:
        return Contexto(obtener(), interprete(), redactor, fabrica_motor, cliente_llm)

    @router.post("/ingesta/correo")
    def post_correo(request: Request, datos: dict[str, Any] = Body(...),
                    proveedor: str | None = Query(None, max_length=40)) -> dict[str, Any]:
        verificar_secreto(request)
        if not correos.permitir(ip_de(request)):
            raise _demasiados(correos, "correos")
        try:
            correo = ingesta_correo.leer_payload(datos, proveedor)
        except ingesta_correo.ProveedorDesconocido as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
        except ValidationError as e:
            campos = ", ".join(".".join(str(p) for p in err["loc"]) for err in e.errors())
            raise HTTPException(status_code=422,
                                detail=f"Correo con formato inválido ({campos}).") from e
        except ingesta_correo.FormatoInvalido as e:
            raise HTTPException(status_code=422,
                                detail=f"Correo con formato inválido ({e}).") from e
        except (AttributeError, TypeError) as e:  # p. ej. un adjunto que no es objeto
            raise HTTPException(status_code=422, detail=(
                "Correo con formato inválido (no calza con el proveedor).")) from e
        try:
            recibido = ingesta_correo.recibir(contexto(), bandeja(), correo)
            return {**recibido, "resumen": resumen_carga(recibido)}
        except Exception as e:
            logger.exception("No se pudo procesar el correo entrante")
            raise HTTPException(status_code=503, detail=(
                "No se pudo procesar el correo. Reintenta en un momento.")) from e

    @router.get("/ingesta/bandeja")
    def get_bandeja() -> list[dict[str, Any]]:
        """Sin los correos archivados por el reinicio total de la demo (`reinicio_total`)."""
        return [vista_publica(c) for c in bandeja().listar() if not c.get("archivado")]

    @router.post("/ingesta/bandeja/{correo_id}/asignar")
    def post_asignar(correo_id: str, cuerpo: AsignacionCorreo,
                     request: Request) -> dict[str, Any]:
        if not asignaciones.permitir(ip_de(request)):
            raise _demasiados(asignaciones, "correos asignados")
        try:
            return vista_publica(ingesta_correo.asignar(
                contexto(), bandeja(), correo_id, cuerpo,
                auditoria.autor_de(request, cuerpo.autor)))
        except NoEncontrado as e:
            raise HTTPException(status_code=404, detail=str(e).strip("'")) from e
        except Conflicto as e:
            raise HTTPException(status_code=409, detail=str(e)) from e
        except subida.SubidaInvalida as e:
            raise HTTPException(status_code=400, detail=str(e)) from e

    @router.post("/ingesta/bandeja/{correo_id}/descartar")
    def post_descartar(correo_id: str, request: Request,
                       cuerpo: DescarteCorreo | None = None) -> dict[str, Any]:
        if not descartes.permitir(ip_de(request)):
            raise _demasiados(descartes, "correos descartados")
        cuerpo = cuerpo or DescarteCorreo()
        try:
            return vista_publica(ingesta_correo.descartar(
                contexto(), bandeja(), correo_id, cuerpo.motivo,
                auditoria.autor_de(request, cuerpo.autor)))
        except NoEncontrado as e:
            raise HTTPException(status_code=404, detail=str(e).strip("'")) from e
        except Conflicto as e:
            raise HTTPException(status_code=409, detail=str(e)) from e

    return router
