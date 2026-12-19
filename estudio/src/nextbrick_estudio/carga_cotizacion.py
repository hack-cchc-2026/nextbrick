"""Cargar una cotización ya validada en una licitación: leer, guardar, hallazgos y agente.

Lo comparten la subida desde la web (`POST /licitaciones/{id}/cotizaciones`) y la ingesta por
correo (`ingesta_correo`), para que una cotización llegue igual venga de donde venga. La
validación de lo que manda el cliente (oferente, extensión, tamaño, rate limit) queda en cada
entrada; aquí se parte de un archivo ya aceptado.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from nextbrick_estudio import agente, invitados, oferente_adjunto, sinonimos, subida
from nextbrick_estudio.agente import FabricaMotor
from nextbrick_estudio.consultas import RedactorLLM
from nextbrick_estudio.interprete import Interprete
from nextbrick_estudio.modelos import Cotizacion
from nextbrick_estudio.servicio import Servicio
from nextbrick_estudio.versiones import Origen

logger = logging.getLogger("nextbrick.estudio.carga_cotizacion")

Json = dict[str, Any]


class ErrorGuardado(RuntimeError):
    """La cotización se leyó pero no se pudo guardar (503)."""


def cargar(servicio: Servicio, licitacion_id: str, oferente: str, nombre_archivo: str,
           contenido: bytes, interprete: Interprete | None,
           redactor: Callable[[], RedactorLLM | None], fabrica_motor: FabricaMotor,
           correr_agente: bool = True, origen: Origen = "subida",
           rut: str | None = None) -> Json:
    """Lee y suma la cotización como versión nueva del oferente (la vigente pasa a ser esta;
    las anteriores quedan en `versiones`). Devuelve la respuesta de `POST /cotizaciones`.
    Lanza `NoEncontrado`, `subida.ArchivoIlegible`, `ErrorGuardado` o
    `invitados.LicitacionCerrada` (cerrada o adjudicada: no se reemplaza nada).

    `rut` (ya validado) queda en la recepción; sin él, el del invitado que calza con el
    oferente (si lo tiene). `rut_valido` dice si su dígito verificador calza (None sin RUT) y
    `aviso_rut` lo explica si no calza: no se rechaza. `hallazgos_nuevos` trae solo los que no
    estaban antes de esta subida.

    `reemplazada` sigue diciendo si ya había una cotización de ese oferente; `version` es el
    número de esta y `version_anterior` el de la que regía (None si es la primera). `ronda`
    es el número de la ronda de mejor oferta abierta en que entró esta versión, o None.

    El agente revisa solo esta cotización (corrida enfocada, `agente_foco`): así la subida
    responde rápido. Con `correr_agente=False`, `corrida_agente` queda en None (la ingesta corre el agente una
    sola vez por correo, después de cargar todos los adjuntos)."""
    cot, rut = leer(servicio, licitacion_id, oferente, nombre_archivo, contenido, interprete,
                    rut)
    return guardar_leida(servicio, licitacion_id, cot, rut, redactor, fabrica_motor,
                         correr_agente, origen)


def leer(servicio: Servicio, licitacion_id: str, oferente: str, nombre_archivo: str,
         contenido: bytes, interprete: Interprete | None,
         rut: str | None = None) -> tuple[Cotizacion, str | None]:
    """Solo lee (no guarda): (cotización, RUT usado). Lanza lo mismo que `cargar` al leer."""
    invitados.exigir_abierta(servicio, licitacion_id)
    base = servicio.resultado(licitacion_id)
    rut = (rut or invitados.rut_de_invitado(servicio, licitacion_id, oferente)
           or oferente_adjunto.rut_del_adjunto(nombre_archivo, contenido))
    return subida.leer(base, oferente, nombre_archivo, contenido,
                       sinonimos.recursos_con_aprendidos(servicio), interprete, rut), rut


def guardar_leida(servicio: Servicio, licitacion_id: str, cot: Cotizacion, rut: str | None,
                  redactor: Callable[[], RedactorLLM | None], fabrica_motor: FabricaMotor,
                  correr_agente: bool = True, origen: Origen = "subida") -> Json:
    """Guarda una cotización ya leída como versión nueva y arma la respuesta de `cargar`."""
    invitados.exigir_abierta(servicio, licitacion_id)
    previos = {h["id"] for h in servicio.hallazgos(licitacion_id)}
    try:
        guardada = servicio.subir_version(licitacion_id, cot, origen)
    except invitados.LicitacionCerrada:
        raise
    except Exception as e:
        logger.exception("No se pudo guardar la cotización subida")
        raise ErrorGuardado(
            "No se pudo guardar la cotización. Intenta de nuevo en un momento.") from e
    hallazgos = [h for h in servicio.hallazgos(licitacion_id)
                 if h["oferente"] == cot.oferente and h["id"] not in previos]
    corrida = (agente.correr_o_cache(servicio, licitacion_id, True, redactor, fabrica_motor,
                                     foco=cot.oferente, canal=origen)
               if correr_agente else None)
    return {"oferente": cot.oferente, "partidas_leidas": subida.partidas_leidas(cot),
            "reemplazada": guardada["reemplazada"], "version": guardada["version"],
            "version_anterior": guardada["version_anterior"],
            "ronda": guardada.get("ronda"),
            "avisos_lectura": list(cot.avisos_lectura),
            "hallazgos_nuevos": hallazgos, "corrida_agente": corrida,
            "rut_valido": invitados.rut_valido(rut), "aviso_rut": invitados.aviso_rut(rut)}
