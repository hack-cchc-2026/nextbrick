"""Rutas del ciclo de la consulta al oferente (las monta `api.crear_router`).

  POST /licitaciones/{id}/hallazgos/{hid}/consulta/enviada   {asunto?, cuerpo?}: marca el
       borrador como enviado (canal "manual": no se envía nada). Máx. 10/min por IP -> 429
  POST /licitaciones/{id}/hallazgos/{hid}/consulta/respuesta {texto, cantidad_corregida?,
       precio_corregido?, adjunta_partida?, criterio?}: registra la respuesta y aplica la
       corrección. `criterio` (o `preset`, como en GET /ranking; en el cuerpo o en la query)
       elige el ranking de antes/después; por defecto «equilibrado». Desconocido -> 422
  GET  /licitaciones/{id}/consultas                          consultas con su estado
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

from nextbrick_estudio import auditoria
from nextbrick_estudio import respuesta_oferente as ro
from nextbrick_estudio.limite import LimitePorIP, ip_de
from nextbrick_estudio.llm import ClienteLLM
from nextbrick_estudio.ponderar import PresetDesconocido
from nextbrick_estudio.servicio import NoEncontrado, Servicio

MAX_ASUNTO = 300
MAX_TEXTO = 20_000
MAX_CRITERIO = 50


def _limpio(valor: str | None) -> str | None:
    return valor.strip() or None if valor is not None else None


class CuerpoEnviada(BaseModel):
    asunto: str | None = Field(None, max_length=MAX_ASUNTO)
    cuerpo: str | None = Field(None, max_length=MAX_TEXTO)
    autor: str | None = None

    _limpiar = field_validator("asunto", "cuerpo")(_limpio)


class CuerpoRespuesta(BaseModel):
    texto: str = Field(min_length=1, max_length=MAX_TEXTO)
    cantidad_corregida: float | None = Field(None, gt=0, allow_inf_nan=False)
    precio_corregido: float | None = Field(None, gt=0, allow_inf_nan=False)
    adjunta_partida: bool = False
    criterio: str | None = Field(None, max_length=MAX_CRITERIO)
    preset: str | None = Field(None, max_length=MAX_CRITERIO)
    autor: str | None = None

    @field_validator("texto")
    @classmethod
    def _no_vacio(cls, valor: str) -> str:
        if not valor.strip():
            raise ValueError("La respuesta del oferente no puede ir vacía")
        return valor.strip()


def agregar_rutas(router: APIRouter, obtener: Callable[[], Servicio],
                  llm: Callable[[], ClienteLLM | None], limite: LimitePorIP) -> None:
    def _limitar(request: Request) -> None:
        if not limite.permitir(ip_de(request)):
            raise HTTPException(status_code=429, headers={"Retry-After": "60"}, detail=(
                f"Demasiadas consultas desde tu conexión (máximo {limite.maximo} por minuto). "
                "Espera un minuto y vuelve a intentarlo."))

    def _correr(funcion: Callable[[], dict[str, Any]]) -> dict[str, Any]:
        try:
            return funcion()
        except NoEncontrado as e:
            raise HTTPException(status_code=404, detail=str(e).strip("'")) from e
        except ro.ConsultaFueraDeOrden as e:
            raise HTTPException(status_code=409, detail=str(e)) from e
        except (ro.CorreccionInvalida, ro.SinConsulta) as e:
            raise HTTPException(status_code=422, detail=str(e)) from e
        except PresetDesconocido as e:
            raise HTTPException(status_code=422, detail=(
                f"Preset desconocido: {e}. Usa uno de {', '.join(obtener().presets())}")) from e

    @router.post("/licitaciones/{licitacion_id}/hallazgos/{hallazgo_id}/consulta/enviada")
    def post_enviada(licitacion_id: str, hallazgo_id: str, request: Request,
                     cuerpo: CuerpoEnviada | None = None) -> dict[str, Any]:
        _limitar(request)
        c = cuerpo or CuerpoEnviada()
        r = _correr(lambda: ro.marcar_enviada(obtener(), licitacion_id, hallazgo_id,
                                              c.asunto, c.cuerpo))
        auditoria.registrar(obtener().repo, licitacion_id=licitacion_id, accion="enviar_consulta",
                            objetivo=hallazgo_id, antes=None, despues={"asunto": r.get("asunto")},
                            autor=auditoria.autor_de(request, c.autor))
        return r

    @router.post("/licitaciones/{licitacion_id}/hallazgos/{hallazgo_id}/consulta/respuesta")
    def post_respuesta(licitacion_id: str, hallazgo_id: str, request: Request,
                       cuerpo: CuerpoRespuesta, criterio: str | None = None,
                       preset: str | None = None) -> dict[str, Any]:
        _limitar(request)
        elegido = (cuerpo.criterio or cuerpo.preset or criterio or preset
                   or ro.PRESET_RANKING).strip()
        r = _correr(lambda: ro.registrar_respuesta(
            obtener(), licitacion_id, hallazgo_id, cuerpo.texto, cuerpo.cantidad_corregida,
            cuerpo.precio_corregido, cuerpo.adjunta_partida, llm, elegido))
        auditoria.registrar(  # la corrección cambia el ranking: queda quién la registró
            obtener().repo, licitacion_id=licitacion_id, accion="registrar_respuesta",
            objetivo=hallazgo_id, antes=None,
            despues={"cantidad_corregida": cuerpo.cantidad_corregida,
                     "precio_corregido": cuerpo.precio_corregido,
                     "adjunta_partida": cuerpo.adjunta_partida,
                     # aditivos: si la cifra nueva le cambió el id al hallazgo, el id nuevo
                     # (objetivo sigue siendo el viejo) y de qué oferente era
                     "id_nuevo": r.get("id_nuevo"),
                     "oferente": (r.get("hallazgo_antes") or r.get("hallazgo_despues")
                                  or {}).get("oferente")},
            autor=auditoria.autor_de(request, cuerpo.autor))
        return r

    @router.get("/licitaciones/{licitacion_id}/consultas")
    def get_consultas(licitacion_id: str) -> list[dict[str, Any]]:
        try:
            return ro.listar(obtener(), licitacion_id)
        except NoEncontrado as e:
            raise HTTPException(status_code=404, detail=str(e).strip("'")) from e
