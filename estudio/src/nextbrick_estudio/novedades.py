"""Novedades: qué pasó en una licitación, para avisar "llegó X y el agente encontró 2 cosas".

No hay tabla propia: todo se deriva de lo que ya se guarda.

- `licitacion_creada`: la licitación creada o copiada (`estudio_licitaciones_creadas`); la copia
  nombra a la original por su nombre (o por su id si ya no existe).
- `cotizacion_recibida`: cotizaciones cargadas desde la web o por correo
  (`estudio_cotizaciones_subidas`, con la hora de llegada); los hallazgos nuevos y si llegó por
  correo salen del evento `subir_cotizacion` / `ingesta_correo` / `asignar_correo` de la
  auditoría.
- `corrida_agente`: corridas del agente (`estudio_corridas`) con su resumen y cuántos
  hallazgos no había visto en corridas anteriores. Las que no encontraron nada nuevo no se
  muestran (meten ruido).
- `consulta_enviada` / `consulta_respondida`: ciclo de la consulta al oferente.
- `adjudicacion`: eventos `adjudicar` de la auditoría.
- `cierre`: eventos `cerrar_contrato` de la auditoría (paso 11).

Los textos los escribe el código (sin modelo). Orden cronológico (de más antigua a más nueva).
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime, timezone
from typing import Any

from nextbrick_estudio import respuesta_oferente, textos
from nextbrick_estudio.modelos import Cotizacion
from nextbrick_estudio.servicio import NoEncontrado, Servicio
from nextbrick_estudio.subida import partidas_leidas

logger = logging.getLogger("nextbrick.estudio.novedades")

Json = dict[str, Any]
MAX_GLOBAL = 50
MAX_DETALLE = 240
# Mismo segundo: la cotización llega antes de que el agente la revise.
ORDEN_TIPO = {"licitacion_creada": 0, "cotizacion_recibida": 1, "corrida_agente": 2,
              "consulta_enviada": 3, "consulta_respondida": 4, "adjudicacion": 5,
              "cierre": 6}


class FechaInvalida(ValueError):
    """`desde` no es una fecha ISO (400)."""


def leer_fecha(texto: str) -> datetime:
    """ISO 8601 (acepta `Z`); sin zona se asume UTC."""
    try:
        fecha = datetime.fromisoformat(texto.strip().replace("Z", "+00:00"))
    except (ValueError, AttributeError) as e:
        raise FechaInvalida(f"«desde» debe ser una fecha ISO 8601 (p. ej. "
                            f"2026-12-19T10:00:00Z), no «{texto}».") from e
    return fecha if fecha.tzinfo else fecha.replace(tzinfo=timezone.utc)


def _corto(texto: str | None) -> str:
    limpio = " ".join((texto or "").split())
    return limpio if len(limpio) <= MAX_DETALLE else limpio[:MAX_DETALLE - 1].rstrip() + "…"


def _plural(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


def _item(licitacion_id: str, fecha: str, tipo: str, titulo: str, detalle: str,
          enlace: Json | None = None) -> Json:
    return {"fecha": fecha, "licitacion_id": licitacion_id, "tipo": tipo, "titulo": titulo,
            "detalle": _corto(detalle), "enlace": enlace or {}}


def _leer(nombre: str, leer: Callable[[], Iterable[Any]]) -> list[Any]:
    """Si una fuente falla, las novedades salen igual sin ella (se avisa en el log)."""
    try:
        return list(leer())
    except Exception:
        logger.warning("No se pudo leer %s para las novedades", nombre, exc_info=True)
        return []


# --- cada fuente ---------------------------------------------------------------------------

def _nombre_original(servicio: Servicio, licitacion_id: str) -> str:
    """El nombre de la licitación original de una copia; su id si ya no existe."""
    try:
        return servicio.resultado_base(licitacion_id).licitacion.nombre or licitacion_id
    except NoEncontrado:
        return licitacion_id
    except Exception:
        logger.warning("No se pudo leer el nombre de %s para las novedades", licitacion_id,
                       exc_info=True)
        return licitacion_id


def _creada(servicio: Servicio, licitacion_id: str) -> list[Json]:
    if servicio.es_demo(licitacion_id):
        return []
    datos = _leer("la licitación creada",
                  lambda: [d for d in [servicio.repo.licitacion_creada(licitacion_id)] if d])
    return [_item(licitacion_id, d["creada_en"], "licitacion_creada",
                  f"Licitación copiada de {_nombre_original(servicio, d['copiada_de'])}"
                  if d.get("copiada_de") else "Licitación creada",
                  f"{d['licitacion']['nombre']}: "
                  f"{_plural(len(d['itemizado']), 'partida', 'partidas')} en el itemizado.")
            for d in datos]


ACCIONES_CORREO = ("ingesta_correo", "asignar_correo")


def _evento_llegada(eventos: list[Mapping[str, Any]], oferente: str,
                    desde: str) -> Mapping[str, Any] | None:
    """El evento de auditoría de esa llegada: subida desde la web o correo procesado."""
    def es_de(e: Mapping[str, Any]) -> bool:
        despues = e.get("despues") or {}
        if e["accion"] == "subir_cotizacion":
            return e.get("objetivo") == oferente
        return (e["accion"] in ACCIONES_CORREO and despues.get("oferente") == oferente
                and despues.get("estado") == "procesado")

    return next((e for e in eventos if e["fecha"] >= desde and es_de(e)), None)


def _cotizaciones(servicio: Servicio, licitacion_id: str,
                  eventos: list[Mapping[str, Any]]) -> list[Json]:
    items = []
    for cot in _leer("las cotizaciones subidas",
                     lambda: servicio.repo.cotizaciones_subidas(licitacion_id)):
        rec = cot["recepcion"]
        partidas = partidas_leidas(Cotizacion.model_validate(cot))
        evento = _evento_llegada(eventos, rec["oferente"], rec["recibido_en"])
        n = (evento.get("despues") or {}).get("hallazgos_nuevos") if evento else None
        por_correo = evento is not None and evento["accion"] in ACCIONES_CORREO
        sufijo = "" if n is None else f", {_plural(n, 'hallazgo', 'hallazgos')}"
        items.append(_item(licitacion_id, rec["recibido_en"], "cotizacion_recibida",
                           f"Llegó {'por correo ' if por_correo else ''}la cotización de "
                           f"{rec['oferente']}",
                           f"{rec['archivo']}: "
                           f"{_plural(partidas, 'partida leída', 'partidas leídas')}{sufijo}."))
    return items


def _ids_vistos(corrida: Mapping[str, Any]) -> set[str]:
    """Hallazgos que el agente miró en la corrida (los que aparecen en sus herramientas)."""
    vistos: set[str] = set()
    for paso in corrida.get("pasos") or []:
        resultado = paso.get("resultado") or {}
        if isinstance(resultado.get("hallazgo_id"), str):
            vistos.add(resultado["hallazgo_id"])
        for clave in ("alertas", "lineas_dudosas"):
            vistos.update(x["hallazgo_id"] for x in resultado.get(clave) or []
                          if isinstance(x, Mapping) and x.get("hallazgo_id"))
    return vistos


def _corridas(servicio: Servicio, licitacion_id: str) -> list[Json]:
    items: list[Json] = []
    previos: set[str] = set()
    for corrida in _leer("las corridas", lambda: servicio.repo.corridas(licitacion_id)):
        vistos = _ids_vistos(corrida)
        nuevos = len(vistos - previos)
        previos = previos | vistos
        if not nuevos:  # sin hallazgos nuevos: ruido
            continue
        titulo = ("El agente revisó la licitación: encontró "
                  f"{_plural(nuevos, 'hallazgo nuevo', 'hallazgos nuevos')}")
        items.append(_item(licitacion_id, corrida["creada_en"], "corrida_agente", titulo,
                           textos.resumen_vigente(corrida.get("resumen")) or "",
                           {"corrida_id": corrida["corrida_id"]}))
    return items


def _consultas(servicio: Servicio, licitacion_id: str) -> list[Json]:
    items: list[Json] = []
    for r in respuesta_oferente.registros(servicio.repo, licitacion_id):
        enlace = {"hallazgo_id": r["hallazgo_id"]}
        envio = r.get("envio") or {}
        if envio.get("enviada_en"):
            items.append(_item(licitacion_id, envio["enviada_en"], "consulta_enviada",
                               f"Consulta enviada a {r['oferente']}",
                               envio.get("asunto") or "", enlace))
        items.extend(_item(licitacion_id, resp["recibida_en"], "consulta_respondida",
                           f"{r['oferente']} respondió la consulta",
                           resp.get("resumen") or resp.get("texto") or "", enlace)
                     for resp in r.get("respuestas") or [])
    return items


def _adjudicaciones(licitacion_id: str, eventos: list[Mapping[str, Any]]) -> list[Json]:
    return [_item(licitacion_id, e["fecha"], "adjudicacion",
                  f"Adjudicada a {e.get('objetivo')}",
                  f"Lo registró {e.get('autor') or 'sin nombre'}. La adjudicación es de la "
                  "persona, no del agente.")
            for e in eventos if e["accion"] == "adjudicar"]


def _cierres(licitacion_id: str, eventos: list[Mapping[str, Any]]) -> list[Json]:
    def detalle(d: Mapping[str, Any]) -> str:
        aumento = textos.porcentaje_dato(d.get("aumento_obra_pct") or 0)
        return (f"Aumento de obra {aumento}, "
                f"{_plural(int(d.get('atraso_dias') or 0), 'día', 'días')} de atraso; "
                f"{_plural(int(d.get('precios_agregados') or 0), 'precio', 'precios')} "
                "al histórico.")

    return [_item(licitacion_id, e["fecha"], "cierre", f"Contrato cerrado con {e.get('objetivo')}",
                  detalle(e.get("despues") or {}))
            for e in eventos if e["accion"] == "cerrar_contrato"]


# --- armado --------------------------------------------------------------------------------

def _clave(item: Json) -> tuple[datetime, int]:
    return leer_fecha(item["fecha"]), ORDEN_TIPO.get(item["tipo"], 9)


def de_licitacion(servicio: Servicio, licitacion_id: str) -> list[Json]:
    """Todas las novedades de la licitación, en orden cronológico."""
    eventos = [dict(e) for e in _leer("la auditoría",
                                      lambda: servicio.repo.eventos(licitacion_id))]
    items = [*_creada(servicio, licitacion_id),
             *_cotizaciones(servicio, licitacion_id, eventos),
             *_corridas(servicio, licitacion_id),
             *_consultas(servicio, licitacion_id),
             *_adjudicaciones(licitacion_id, eventos),
             *_cierres(licitacion_id, eventos)]
    return sorted(items, key=_clave)


def filtrar(items: list[Json], desde: datetime | None) -> list[Json]:
    return items if desde is None else [i for i in items if leer_fecha(i["fecha"]) > desde]


def respuesta(items: list[Json], desde: datetime | None, licitacion_id: str | None) -> Json:
    """`hasta` es la fecha de la última novedad: el front la guarda como próximo `desde`."""
    vistas = filtrar(items, desde)
    base = {"licitacion_id": licitacion_id} if licitacion_id else {}
    return {**base, "desde": desde.isoformat() if desde else None,
            "hasta": vistas[-1]["fecha"] if vistas else None,
            "no_vistas": len(vistas), "novedades": vistas}


def globales(servicio: Servicio, desde: datetime | None) -> Json:
    """Las últimas `MAX_GLOBAL` novedades de todas las licitaciones (cronológicas)."""
    todas = sorted((i for lic in servicio.ids_licitaciones()
                    for i in de_licitacion(servicio, lic)), key=_clave)
    filtradas = filtrar(todas, desde)
    salida = respuesta(filtradas[-MAX_GLOBAL:], None, None)
    return {**salida, "desde": desde.isoformat() if desde else None,
            "no_vistas": len(filtradas)}
