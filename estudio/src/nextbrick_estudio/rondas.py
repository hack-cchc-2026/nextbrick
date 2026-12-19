"""Rondas de mejor oferta («mejor y última oferta») antes de adjudicar.

Se abre una ronda con los oferentes elegidos (por omisión, los 3 primeros del ranking vigente
con el preset del mandante) y una fecha límite. Mientras está abierta, cada cotización que
suben esos oferentes queda como versión de la ronda (`versiones.registrar`); si llega después
de la fecha límite igual se guarda, marcada `fuera_de_plazo`. Al cerrarla se devuelve el
ranking antes y después y el ahorro contra la ronda anterior (la foto del ranking al abrir).

Solo una ronda abierta a la vez. El agente nunca abre ni cierra rondas: lo hace la persona.
El borrador de la solicitud lo redacta el modelo si hay (con tope y timeout de `llm`), y si no,
o si cita una cifra que no venía, una plantilla. No se envía nada.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Mapping, Sequence
from datetime import date, datetime, time, timedelta, timezone, tzinfo
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, Field

from nextbrick_estudio import textos
from nextbrick_estudio.llm import ClienteLLM, pedir_estructurado
from nextbrick_estudio.pipeline import clave_oferente
from nextbrick_estudio.repositorio import Repositorio, ahora_iso

if TYPE_CHECKING:
    from nextbrick_estudio.servicio import Servicio

logger = logging.getLogger("nextbrick.estudio.rondas")

OFERENTES_POR_DEFECTO = 3
MAX_OFERENTES = 10
MAX_NOTA = 500
MAX_TOKENS = 900
FIRMA = "Saludos cordiales,\nEquipo de Estudio de Propuestas"
_NUMERO = re.compile(r"\d+")

Json = dict[str, Any]


class RondaInvalida(ValueError):
    """Datos de la ronda que no sirven (400)."""


class RondaEnConflicto(ValueError):
    """Ya hay una ronda abierta, o la ronda ya está cerrada (409)."""


class RondaNoEncontrada(LookupError):
    """No existe esa ronda (404)."""


# --- lectura ----------------------------------------------------------------------------------

def _rondas(repo: Repositorio, licitacion_id: str) -> list[Json]:
    return [dict(r) for r in repo.rondas(licitacion_id)]


def abierta(repo: Repositorio, licitacion_id: str) -> Json | None:
    return next((r for r in _rondas(repo, licitacion_id) if r["estado"] == "abierta"), None)


def abierta_para(repo: Repositorio, licitacion_id: str, clave: str) -> Json | None:
    """La ronda abierta en que participa ese oferente (por clave), o None. Nunca lanza: si no
    se puede leer, la subida queda como versión sin ronda."""
    try:
        r = abierta(repo, licitacion_id)
    except Exception:
        logger.warning("No se pudieron leer las rondas", exc_info=True)
        return None
    if r is None or clave not in {clave_oferente(o) for o in r["oferentes"]}:
        return None
    return r


FIN_DEL_DIA = time(23, 59, 59)
_CHILE_RESPALDO = timezone(timedelta(hours=-3))  # sin tzdata: horario de verano


def zona_chile() -> tzinfo:
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo("America/Santiago")
    except Exception:  # noqa: BLE001 - sin tzdata en el entorno
        return _CHILE_RESPALDO


def _limite(fecha_limite: str) -> datetime:
    """Fecha límite como datetime con zona. Se lee en hora de Chile: una fecha sola vale
    hasta las 23:59:59 de ese día en Chile, y una fecha con hora sin zona, a esa hora en
    Chile (no en UTC: el 24 vencía el 24 a las 20:59)."""
    try:
        if len(fecha_limite) == 10:
            d = date.fromisoformat(fecha_limite)
            return datetime.combine(d, FIN_DEL_DIA, zona_chile())
        dt = datetime.fromisoformat(fecha_limite.replace("Z", "+00:00"))
    except ValueError as e:
        raise RondaInvalida(f"fecha_limite inválida ({fecha_limite!r}): usa AAAA-MM-DD o "
                            "AAAA-MM-DDTHH:MM") from e
    return dt if dt.tzinfo else dt.replace(tzinfo=zona_chile())


def fuera_de_plazo(ronda: Mapping[str, Any], ahora: datetime | None = None) -> bool:
    try:
        return (ahora or datetime.now(timezone.utc)) > _limite(ronda["fecha_limite"])
    except (RondaInvalida, KeyError):
        return False


def _respuestas(servicio: Servicio, licitacion_id: str, ronda: Mapping[str, Any]) -> list[Json]:
    """Quién subió una versión en esta ronda (la última de cada oferente)."""
    salida = []
    for oferente in ronda["oferentes"]:
        versiones = servicio.repo.versiones_cotizacion(licitacion_id, clave_oferente(oferente))
        de_ronda = [v for v in versiones if v.get("ronda") == ronda["numero"]]
        if de_ronda:
            v = de_ronda[-1]
            salida.append({"oferente": oferente, "version": v["numero"],
                           "creado_en": v.get("creado_en"),
                           "fuera_de_plazo": bool(v.get("fuera_de_plazo"))})
    return salida


def listar(servicio: Servicio, licitacion_id: str) -> list[Json]:
    servicio.resultado_base(licitacion_id)  # NoEncontrado si no existe
    return [{**r, "respuestas": _respuestas(servicio, licitacion_id, r)}
            for r in _rondas(servicio.repo, licitacion_id)]


# --- ranking ------------------------------------------------------------------------------------

def preset_mandante(servicio: Servicio, licitacion_id: str) -> str:
    """El criterio que eligió el mandante al crear la licitación (las demo: el por omisión)."""
    from nextbrick_estudio.licitaciones_creadas import CRITERIO_POR_DEFECTO
    try:
        datos = servicio.repo.licitacion_creada(licitacion_id)
    except Exception:
        logger.warning("No se pudo leer la licitación creada", exc_info=True)
        datos = None
    criterio = (datos or {}).get("criterio_mandante") or CRITERIO_POR_DEFECTO
    return criterio if criterio in servicio.presets() else CRITERIO_POR_DEFECTO


def _foto(servicio: Servicio, licitacion_id: str, preset: str) -> list[Json]:
    """El ranking reducido a lo que se compara antes/después, con la versión vigente."""
    from nextbrick_estudio import versiones
    rk = servicio.ranking(licitacion_id, preset)
    return [{"oferente": o["oferente"], "posicion": o["posicion"], "puntaje": o["puntaje"],
             "ofertado": o["ofertado"], "ajustado": o["ajustado"],
             "version": versiones.numero_vigente(servicio, licitacion_id, o["oferente"])}
            for o in rk["oferentes"]]


def _elegir_oferentes(servicio: Servicio, licitacion_id: str, pedidos: Sequence[str] | None,
                      foto: Sequence[Json]) -> list[str]:
    if not pedidos:
        elegidos = [f["oferente"] for f in sorted(foto, key=lambda f: f["posicion"])
                    [:OFERENTES_POR_DEFECTO]]
        if not elegidos:
            raise RondaInvalida("No hay oferentes en el ranking para abrir una ronda.")
        return elegidos
    cots = servicio.resultado(licitacion_id).cotizaciones
    por_clave = {clave_oferente(n): c.oferente for c in cots
                 for n in (c.oferente, c.recepcion.corto)}
    elegidos: list[str] = []
    for pedido in pedidos:
        nombre = por_clave.get(clave_oferente(pedido or ""))
        if nombre is None:
            raise RondaInvalida(f"{pedido} no cotizó en {licitacion_id}. Oferentes: "
                                f"{', '.join(c.oferente for c in cots)}")
        elegidos = elegidos if nombre in elegidos else [*elegidos, nombre]
    if len(elegidos) > MAX_OFERENTES:
        raise RondaInvalida(f"Máximo {MAX_OFERENTES} oferentes por ronda.")
    return elegidos


# --- borrador de la solicitud ---------------------------------------------------------------------

class SolicitudLLM(BaseModel):
    asunto: str = Field(description="Asunto breve del correo")
    cuerpo: str = Field(description="Cuerpo del correo, cordial, breve, con saludo y firma")


def _plantilla(licitacion: str, numero: int, fecha_limite: str, nota: str | None) -> Json:
    extra = f"\n\n{nota}" if nota else ""
    plazo = textos.fecha(fecha_limite)
    cuerpo = (
        "Estimado oferente:\n\n"
        f"Agradecemos su participación en la licitación «{licitacion}». Antes de adjudicar, "
        f"abrimos la ronda {numero} de mejor y última oferta con los oferentes mejor evaluados, "
        "entre los que se encuentra su empresa.\n\n"
        f"Le pedimos enviar su cotización corregida a más tardar el {plazo}, en el mismo "
        "formato de la original y con todas las partidas del itemizado. Si no envía una nueva "
        "cotización, se considerará vigente la última que nos hizo llegar. Esta será la última "
        f"instancia para ajustar precios antes de la adjudicación.{extra}\n\n{FIRMA}")
    return {"asunto": f"Solicitud de mejor y última oferta · {licitacion} · ronda {numero}",
            "cuerpo": cuerpo, "generado_por": "plantilla", "aviso_modelo": None}


def _cifras_permitidas(*textos: str | None) -> set[str]:
    return {n for t in textos if t for n in _NUMERO.findall(t)}


def solicitud(licitacion: str, numero: int, fecha_limite: str, nota: str | None,
              cliente: ClienteLLM | None) -> Json:
    """Borrador del correo a los oferentes de la ronda. Nunca menciona precios de otros."""
    plantilla = _plantilla(licitacion, numero, fecha_limite, nota)
    if cliente is None:
        return plantilla
    system = ("Redactas correos formales en español de Chile para un equipo de estudio de "
              "propuestas de construcción. Nunca mencionas precios, montos, posiciones en el "
              "ranking ni nombres de otros oferentes. No inventas cifras.")
    user = (f"Redacta la solicitud de mejor y última oferta (ronda {numero}) de la licitación "
            f"«{licitacion}». Fecha límite de envío: {textos.fecha(fecha_limite)}. Debe pedir "
            "la cotización "
            "corregida en el mismo formato y con todas las partidas, y aclarar que si no envía "
            "una nueva rige la última. Firma: Equipo de Estudio de Propuestas."
            + (f" Agrega esta nota de la persona: {nota}" if nota else ""))
    try:
        r = pedir_estructurado(system, user, SolicitudLLM, cliente=cliente,
                               max_tokens=MAX_TOKENS)
    except Exception:  # el modelo nunca rompe el flujo
        logger.warning("Falló la redacción de la solicitud de mejor oferta", exc_info=True)
        return plantilla
    salida = r.salida
    if not isinstance(salida, SolicitudLLM):
        return {**plantilla, "aviso_modelo": r.aviso_modelo}
    permitidas = _cifras_permitidas(licitacion, str(numero), fecha_limite,
                                    textos.fecha(fecha_limite), nota)
    citadas = _cifras_permitidas(salida.asunto, salida.cuerpo)
    if not citadas <= permitidas:
        logger.info("La solicitud del modelo citó cifras que no venían: se usa la plantilla")
        return plantilla
    return {"asunto": salida.asunto.strip(), "cuerpo": salida.cuerpo.strip(),
            "generado_por": "modelo", "aviso_modelo": None}


# --- abrir y cerrar -------------------------------------------------------------------------------

def abrir(servicio: Servicio, licitacion_id: str, oferentes: Sequence[str] | None,
          fecha_limite: str, nota: str | None = None, preset: str | None = None,
          cliente: ClienteLLM | None = None) -> Json:
    r = servicio.resultado(licitacion_id)  # NoEncontrado si no existe
    limite = (fecha_limite or "").strip()
    if not limite:
        raise RondaInvalida("Falta fecha_limite (AAAA-MM-DD).")
    if _limite(limite) < datetime.now(timezone.utc):
        raise RondaInvalida(f"La fecha límite {limite} ya pasó.")
    nota_limpia = " ".join((nota or "").split())[:MAX_NOTA] or None
    preset = preset or preset_mandante(servicio, licitacion_id)
    if preset not in servicio.presets():
        raise RondaInvalida(f"Preset desconocido: {preset}. Usa uno de "
                            f"{', '.join(servicio.presets())}")
    previas = _rondas(servicio.repo, licitacion_id)
    if any(x["estado"] == "abierta" for x in previas):
        raise RondaEnConflicto("Ya hay una ronda abierta: ciérrala antes de abrir otra.")
    foto = _foto(servicio, licitacion_id, preset)
    elegidos = _elegir_oferentes(servicio, licitacion_id, oferentes, foto)
    numero = max((x["numero"] for x in previas), default=0) + 1
    datos = {"numero": numero, "estado": "abierta", "oferentes": elegidos,
             "fecha_limite": limite, "nota": nota_limpia, "preset": preset,
             "abierta_en": ahora_iso(), "cerrada_en": None, "ranking_antes": foto,
             "ranking_despues": None, "resultado": None,
             "solicitud": solicitud(r.licitacion.nombre, numero, limite, nota_limpia, cliente)}
    servicio.repo.guardar_ronda(licitacion_id, numero, datos)
    return {**datos, "respuestas": []}


def _lider(foto: Sequence[Json]) -> str | None:
    return next((f["oferente"] for f in foto if f["posicion"] == 1), None)


def _comparar(oferentes: Sequence[str], antes: Sequence[Json], despues: Sequence[Json],
              respuestas: Sequence[Json]) -> Json:
    por_antes = {f["oferente"]: f for f in antes}
    por_despues = {f["oferente"]: f for f in despues}
    respondieron = {r["oferente"] for r in respuestas}
    filas = []
    for o in oferentes:
        a, d = por_antes.get(o) or {}, por_despues.get(o) or {}
        ahorro = (round(a["ofertado"] - d["ofertado"], 2)
                  if a.get("ofertado") is not None and d.get("ofertado") is not None else None)
        filas.append({"oferente": o, "respondio": o in respondieron,
                      "posicion_antes": a.get("posicion"), "posicion_despues": d.get("posicion"),
                      "ofertado_antes": a.get("ofertado"), "ofertado_despues": d.get("ofertado"),
                      "version_antes": a.get("version"), "version_despues": d.get("version"),
                      "ahorro_clp": ahorro})
    mejor_antes = min((f["ofertado_antes"] for f in filas if f["ofertado_antes"] is not None),
                      default=None)
    mejor_despues = min((f["ofertado_despues"] for f in filas
                         if f["ofertado_despues"] is not None), default=None)
    return {"oferentes": filas,
            "ahorro_total_clp": round(sum(f["ahorro_clp"] or 0 for f in filas), 2),
            "mejor_oferta_antes_clp": mejor_antes, "mejor_oferta_despues_clp": mejor_despues,
            "ahorro_mejor_oferta_clp": (round(mejor_antes - mejor_despues, 2)
                                        if mejor_antes is not None and mejor_despues is not None
                                        else None),
            "lider_antes": _lider(antes), "lider_despues": _lider(despues),
            "respondieron": len(respondieron), "invitados": len(oferentes)}


def cerrar(servicio: Servicio, licitacion_id: str, numero: int) -> Json:
    servicio.resultado_base(licitacion_id)  # NoEncontrado si no existe
    ronda = next((x for x in _rondas(servicio.repo, licitacion_id) if x["numero"] == numero),
                 None)
    if ronda is None:
        raise RondaNoEncontrada(f"No existe la ronda {numero} en {licitacion_id}")
    if ronda["estado"] != "abierta":
        raise RondaEnConflicto(f"La ronda {numero} ya está cerrada.")
    despues = _foto(servicio, licitacion_id, ronda["preset"])
    respuestas = _respuestas(servicio, licitacion_id, ronda)
    cerrada = {**ronda, "estado": "cerrada", "cerrada_en": ahora_iso(),
               "ranking_despues": despues,
               "resultado": _comparar(ronda["oferentes"], ronda["ranking_antes"], despues,
                                      respuestas)}
    servicio.repo.guardar_ronda(licitacion_id, numero, cerrada)
    return {**cerrada, "respuestas": respuestas}
