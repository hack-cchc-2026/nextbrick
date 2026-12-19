"""Auditoría: quién decidió qué y cuándo (tabla `estudio_auditoria`, o memoria).

Cada acción que escribe pasa por una función de este módulo: hace la acción con el
`Servicio` de siempre (la respuesta no cambia) y deja un evento
`{fecha, licitacion_id, accion, objetivo, antes, despues, autor}`.

`autor` es un texto corto que escribe la persona (p. ej. sus iniciales); llega en el cuerpo
(`autor`) o en la cabecera `X-Autor`, y si no viene queda "sin nombre". No hay login: no se
guarda ningún otro dato de la persona. Si la auditoría falla, la acción igual se hace (se
avisa en el log): el registro nunca bloquea el trabajo.
"""

from __future__ import annotations

import logging
import unicodedata
from collections.abc import Mapping
from typing import Any

from fastapi import Request
from pydantic import BaseModel

from nextbrick_estudio.modelos import TipoAlerta
from nextbrick_estudio.repositorio import Repositorio, ahora_iso
from nextbrick_estudio.servicio import Decision, Servicio

logger = logging.getLogger("nextbrick.estudio.auditoria")

AUTOR_POR_DEFECTO = "sin nombre"
MAX_AUTOR = 40
CABECERA_AUTOR = "X-Autor"

Json = dict[str, Any]


class CuerpoAutor(BaseModel):
    """Cuerpo opcional de las acciones sin otros campos (reiniciar, correr el agente)."""

    autor: str | None = None


def limpiar_autor(valor: str | None) -> str:
    """Sin caracteres de control, espacios unificados y máximo `MAX_AUTOR` caracteres."""
    if not valor:
        return AUTOR_POR_DEFECTO
    visibles = "".join(c for c in valor if unicodedata.category(c)[0] != "C")
    limpio = " ".join(visibles.split())[:MAX_AUTOR].strip()
    return limpio or AUTOR_POR_DEFECTO


def _de_cabecera(request: Request) -> str | None:
    crudo = request.headers.get(CABECERA_AUTOR)
    if not crudo:
        return None
    try:  # Starlette lee las cabeceras como latin-1; si venían en UTF-8, se recuperan
        return crudo.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return crudo


def autor_de(request: Request, del_cuerpo: str | None = None) -> str:
    """El del cuerpo manda; si no, la cabecera `X-Autor`; si no, "sin nombre"."""
    return limpiar_autor(del_cuerpo if del_cuerpo and del_cuerpo.strip()
                         else _de_cabecera(request))


def registrar(repo: Repositorio, *, licitacion_id: str | None, accion: str,
              objetivo: str | None, antes: Any, despues: Any, autor: str) -> None:
    evento = {"fecha": ahora_iso(), "licitacion_id": licitacion_id, "accion": accion,
              "objetivo": objetivo, "antes": antes, "despues": despues,
              "autor": limpiar_autor(autor)}
    try:
        repo.registrar_evento(evento)
    except Exception:
        logger.warning("No se pudo registrar el evento de auditoría %s", accion, exc_info=True)


def eventos(repo: Repositorio, licitacion_id: str | None = None) -> list[Json]:
    return [dict(e) for e in repo.eventos(licitacion_id)]


# --- acciones auditadas -------------------------------------------------------

def _codigo_aprendido(h: Mapping[str, Any]) -> str | None:
    aprendido = h.get("sinonimo_aprendido")
    return aprendido.get("codigo") if aprendido else None


def decidir(servicio: Servicio, hallazgo_id: str, decision: Decision, autor: str,
            codigo: str | None = None) -> Json:
    """Confirmar/descartar un hallazgo. `despues.oferente` dice de quién era (aditivo). En una
    partida dudosa eso corrige el código (aprende u olvida el sinónimo): queda un segundo evento
    `corregir_codigo`."""
    licitacion_id, antes = servicio.ubicar(hallazgo_id)
    despues = servicio.decidir(hallazgo_id, decision, autor, codigo)
    dudosa = antes["tipo"] == TipoAlerta.CODIGO_DUDOSO.value
    sugerido = {"codigo": despues.get("codigo"),
                "codigo_sugerido": despues.get("codigo_sugerido")} if dudosa else {}
    registrar(servicio.repo, licitacion_id=licitacion_id, accion="decidir_hallazgo",
              objetivo=hallazgo_id, antes={"estado": antes["estado"]},
              despues={"estado": despues["estado"], "oferente": antes.get("oferente"),
                       **sugerido},
              autor=autor)
    if dudosa:
        codigo_antes, codigo_despues = _codigo_aprendido(antes), _codigo_aprendido(despues)
        if codigo_antes != codigo_despues:
            registrar(servicio.repo, licitacion_id=licitacion_id, accion="corregir_codigo",
                      objetivo=antes.get("texto_original"),
                      antes={"codigo": codigo_antes},
                      despues={"codigo": codigo_despues},
                      autor=autor)
    return despues


def adjudicar(servicio: Servicio, licitacion_id: str, oferente: str, autor: str,
              criterio: str | None = None) -> Json:
    previa = servicio.repo.adjudicacion(licitacion_id)
    respuesta = servicio.adjudicar(licitacion_id, oferente, criterio)
    registrar(servicio.repo, licitacion_id=licitacion_id, accion="adjudicar",
              objetivo=respuesta["oferente"],
              antes={"oferente": previa.oferente if previa else None},
              despues={"oferente": respuesta["oferente"],
                       "borro_cierre": respuesta["borro_cierre"]}, autor=autor)
    return respuesta


def _estado_licitacion(servicio: Servicio, licitacion_id: str) -> Json:
    adj = servicio.repo.adjudicacion(licitacion_id)
    return {"decisiones": len(servicio.repo.decisiones(licitacion_id)),
            "adjudicacion": adj.oferente if adj else None,
            "cotizaciones_subidas": len(servicio.repo.cotizaciones_subidas(licitacion_id))}


def _cierre_borrado(servicio: Servicio, licitacion_id: str) -> Json:
    """Para el evento `reiniciar`: si había un cierre de contrato (que reiniciar borra)."""
    try:
        cierre = servicio.cierres.cierre(licitacion_id)
    except Exception:
        logger.warning("No se pudo leer el cierre de %s", licitacion_id, exc_info=True)
        cierre = None
    if cierre is None:
        return {"borro_cierre": False}
    return {"borro_cierre": True, "cierre_oferente": cierre.oferente,
            "aumento_obra_pct": cierre.aumento_obra_pct}


def reiniciar(servicio: Servicio, licitacion_id: str, autor: str) -> Json:
    """Reinicia la licitación y lo deja registrado. La auditoría NO se borra. El evento dice
    en `despues` si se borró un cierre de contrato (`borro_cierre` y, si hubo, su resumen)."""
    servicio.resultado_base(licitacion_id)  # 404 antes de leer nada
    antes = _estado_licitacion(servicio, licitacion_id)
    cierre = _cierre_borrado(servicio, licitacion_id)
    respuesta = servicio.reiniciar(licitacion_id)
    registrar(servicio.repo, licitacion_id=licitacion_id, accion="reiniciar",
              objetivo=licitacion_id, antes=antes,
              despues={**_estado_licitacion(servicio, licitacion_id), **cierre}, autor=autor)
    return respuesta


def subir_cotizacion(servicio: Servicio, licitacion_id: str, respuesta: Mapping[str, Any],
                     archivo: str, autor: str) -> None:
    registrar(servicio.repo, licitacion_id=licitacion_id, accion="subir_cotizacion",
              objetivo=respuesta["oferente"],
              antes={"reemplazada": respuesta["reemplazada"],
                     "version": respuesta.get("version_anterior")},
              despues={"archivo": archivo, "partidas_leidas": respuesta["partidas_leidas"],
                       "hallazgos_nuevos": len(respuesta["hallazgos_nuevos"]),
                       "version": respuesta.get("version")},
              autor=autor)


def correr_agente(servicio: Servicio, licitacion_id: str, corrida: Mapping[str, Any],
                  autor: str) -> None:
    """Solo las corridas nuevas (las de caché no escriben nada)."""
    if corrida.get("desde_cache"):
        return
    registrar(servicio.repo, licitacion_id=licitacion_id, accion="correr_agente",
              objetivo=corrida.get("corrida_id"), antes=None,
              despues={"corrida_id": corrida.get("corrida_id"), "modo": corrida.get("modo"),
                       "alcance": corrida.get("alcance")},
              autor=autor)


def crear_licitacion(servicio: Servicio, campos: Mapping[str, str], archivo: str,
                     contenido: bytes, autor: str,
                     extra: Mapping[str, Any] | None = None) -> Json:
    """Crea la licitación (misma respuesta de siempre) y deja el evento `crear_licitacion`."""
    respuesta = servicio.crear_licitacion(campos, archivo, contenido, extra)
    registrar(servicio.repo, licitacion_id=respuesta["id"], accion="crear_licitacion",
              objetivo=respuesta["id"], antes=None,
              despues={"nombre": respuesta.get("nombre"), "region": respuesta.get("region"),
                       "archivo_itemizado": archivo, "partidas": respuesta.get("partidas"),
                       "origen": respuesta.get("origen")},
              autor=autor)
    return respuesta


def borrar_licitacion(servicio: Servicio, licitacion_id: str, autor: str) -> Json:
    """Borra una licitación creada y deja el evento `borrar_licitacion` (la auditoría queda)."""
    previa = next((l for l in servicio.licitaciones() if l.get("id") == licitacion_id), None)
    respuesta = servicio.borrar_licitacion(licitacion_id)
    registrar(servicio.repo, licitacion_id=licitacion_id, accion="borrar_licitacion",
              objetivo=licitacion_id,
              antes={"nombre": previa.get("nombre") if previa else None,
                     "n_cotizaciones": previa.get("n_cotizaciones") if previa else None},
              despues={"borro_cierre": respuesta["borro_cierre"]}, autor=autor)
    return respuesta


def cargar_presupuesto(servicio: Servicio, licitacion_id: str, pus: Mapping[str, float],
                       archivo: str | None, autor: str) -> Json:
    """Carga (o reemplaza) el presupuesto del estudio y deja el evento `cargar_presupuesto`."""
    antes = servicio.presupuesto(licitacion_id)
    servicio.guardar_presupuesto(licitacion_id, pus, archivo, autor)
    despues = servicio.presupuesto(licitacion_id)
    registrar(servicio.repo, licitacion_id=licitacion_id, accion="cargar_presupuesto",
              objetivo=licitacion_id,
              antes={"total": antes["total"], "origen": antes["origen"]},
              despues={"total": despues["total"], "origen": despues["origen"],
                       "partidas_cargadas": len(pus), "archivo": archivo},
              autor=autor)
    return despues


def _moneda_iva(c: Mapping[str, Any]) -> Json:
    return {"moneda": c.get("moneda_original"), "iva": c.get("iva_original"),
            "factor_aplicado": c.get("factor_aplicado"), "neto_ofertado": c.get("neto_ofertado")}


def corregir_normalizacion(servicio: Servicio, licitacion_id: str, oferente: str,
                           moneda: str | None, iva: str | None, autor: str) -> Json:
    """La persona corrige la moneda/IVA detectados de una cotización: evento
    `corregir_normalizacion` con lo que había y lo que quedó."""
    nombre = servicio.cotizacion_de(licitacion_id, oferente).oferente
    antes = servicio.cotizacion_json(licitacion_id, nombre)
    despues = servicio.corregir_normalizacion(licitacion_id, nombre, moneda, iva)  # type: ignore[arg-type]
    registrar(servicio.repo, licitacion_id=licitacion_id, accion="corregir_normalizacion",
              objetivo=nombre, antes=_moneda_iva(antes), despues=_moneda_iva(despues),
              autor=autor)
    return despues
