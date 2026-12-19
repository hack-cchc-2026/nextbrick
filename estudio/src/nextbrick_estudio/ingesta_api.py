"""Rutas de la ingesta de cotizaciones por correo (montadas en `/api/estudio`).

  POST /ingesta/correo                     webhook de correo entrante (formato propio o
                                           Postmark). Exige el secreto `INGESTA_SECRETO` en la
                                           cabecera `X-Ingesta-Secreto` (o como contraseña de
                                           HTTP Basic). Sin la variable: 503.
  GET  /ingesta/bandeja                    correos recibidos con su estado y motivo
  POST /ingesta/bandeja/{id}/asignar       {licitacion_id, oferente}: la persona rutea un correo
                                           `sin_licitacion` o `error` y se procesa
"""

from __future__ import annotations

import base64
import binascii
import hmac
import logging
import os
from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, Body, HTTPException, Request
from pydantic import ValidationError

from nextbrick_estudio import auditoria, ingesta_correo, subida
from nextbrick_estudio.agente import FabricaMotor
from nextbrick_estudio.consultas import RedactorLLM
from nextbrick_estudio.ingesta_bandeja import Bandeja
from nextbrick_estudio.ingesta_correo import AsignacionCorreo, Conflicto, Contexto
from nextbrick_estudio.interprete import Interprete
from nextbrick_estudio.limite import LimitePorIP, ip_de
from nextbrick_estudio.servicio import NoEncontrado, Servicio

logger = logging.getLogger("nextbrick.estudio.ingesta")

VARIABLE_SECRETO = "INGESTA_SECRETO"
CABECERA_SECRETO = "X-Ingesta-Secreto"
MAX_CORREOS_POR_MINUTO = 20
MAX_ASIGNACIONES_POR_MINUTO = 3


def _secreto_del_pedido(request: Request) -> str:
    directo = request.headers.get(CABECERA_SECRETO)
    if directo:
        return directo
    autorizacion = request.headers.get("authorization", "")
    if autorizacion.lower().startswith("basic "):
        try:
            usuario_clave = base64.b64decode(autorizacion[6:].strip()).decode("utf-8")
        except (binascii.Error, UnicodeDecodeError):
            return ""
        return usuario_clave.partition(":")[2]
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
                         limite_asignar: LimitePorIP | None = None) -> APIRouter:
    router = APIRouter(tags=["ingesta"])
    correos = limite_correos or LimitePorIP(maximo=MAX_CORREOS_POR_MINUTO)
    asignaciones = limite_asignar or LimitePorIP(maximo=MAX_ASIGNACIONES_POR_MINUTO)

    def contexto() -> Contexto:
        return Contexto(obtener(), interprete(), redactor, fabrica_motor)

    @router.post("/ingesta/correo")
    def post_correo(request: Request,
                    datos: dict[str, Any] = Body(...)) -> dict[str, Any]:
        verificar_secreto(request)
        if not correos.permitir(ip_de(request)):
            raise _demasiados(correos, "correos")
        try:
            correo = ingesta_correo.leer_payload(datos)
        except ValidationError as e:
            campos = ", ".join(".".join(str(p) for p in err["loc"]) for err in e.errors())
            raise HTTPException(status_code=422,
                                detail=f"Correo con formato inválido ({campos}).") from e
        try:
            return ingesta_correo.recibir(contexto(), bandeja(), correo)
        except Exception as e:
            logger.exception("No se pudo procesar el correo entrante")
            raise HTTPException(status_code=503, detail=(
                "No se pudo procesar el correo. Reintenta en un momento.")) from e

    @router.get("/ingesta/bandeja")
    def get_bandeja() -> list[dict[str, Any]]:
        return bandeja().listar()

    @router.post("/ingesta/bandeja/{correo_id}/asignar")
    def post_asignar(correo_id: str, cuerpo: AsignacionCorreo,
                     request: Request) -> dict[str, Any]:
        if not asignaciones.permitir(ip_de(request)):
            raise _demasiados(asignaciones, "correos asignados")
        try:
            return ingesta_correo.asignar(contexto(), bandeja(), correo_id, cuerpo,
                                          auditoria.autor_de(request, cuerpo.autor))
        except NoEncontrado as e:
            raise HTTPException(status_code=404, detail=str(e).strip("'")) from e
        except Conflicto as e:
            raise HTTPException(status_code=409, detail=str(e)) from e
        except subida.SubidaInvalida as e:
            raise HTTPException(status_code=400, detail=str(e)) from e

    return router
