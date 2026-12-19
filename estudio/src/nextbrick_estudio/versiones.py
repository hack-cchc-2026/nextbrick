"""Versiones de la cotización de un oferente: cada subida es una versión nueva (v1, v2...).

Los oferentes mandan una cotización corregida después de una consulta o en una ronda de mejor
oferta (`rondas`). La vigente es la última, salvo que la persona vuelva a una anterior
(`volver`, queda en la auditoría); las anteriores quedan guardadas.

- En las licitaciones demo, la cotización de la carpeta es la v1 (`origen: "demo"`, no se
  guarda: se arma desde la carpeta) y la primera subida de ese oferente es la v2.
- La versión vigente es la que está en `cotizaciones_subidas` (lo que lee `Servicio.resultado`);
  volver a la v1 demo es quitar la subida.
- Las subidas anteriores a este módulo (sin versión guardada) se toman como una versión
  `subida` y se guardan al llegar la siguiente.
- `origen` dice por dónde llegó: `subida` (web), `correo` (`ingesta_correo`), `api` (un
  script por la API) o `demo`. La subida vigente guarda además el origen público
  (`origen.py`: `web`, `correo`, `api`) para que el listado no lea las versiones.

El diff compara dos versiones por CÓDIGO NextBrick (las líneas sin código, por su texto).
"""

from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, Literal

from nextbrick_estudio import invitados, rondas
from nextbrick_estudio import origen as origen_publico
from nextbrick_estudio.modelos import Alerta, Cotizacion, Resultado
from nextbrick_estudio.numeros import normalizar_texto
from nextbrick_estudio.pipeline import armar, clave_oferente
from nextbrick_estudio.repositorio import ahora_iso
from nextbrick_estudio.subida import PARTIDAS

if TYPE_CHECKING:
    from nextbrick_estudio.servicio import Servicio

logger = logging.getLogger("nextbrick.estudio.versiones")

Origen = Literal["subida", "correo", "demo", "api"]
ORIGENES: tuple[str, ...] = ("subida", "correo", "demo", "api")
TOLERANCIA_CLP = 0.5
TOLERANCIA_CANTIDAD = 1e-6

Json = dict[str, Any]


class VersionNoEncontrada(LookupError):
    """El oferente no cotizó o no tiene esa versión (404)."""


def exigir_no_adjudicada(servicio: Servicio, licitacion_id: str) -> None:
    """Adjudicada, la cotización con que se decidió ya no se reemplaza (ni con una subida ni
    volviendo a otra versión): lanza `invitados.LicitacionCerrada` (409)."""
    if servicio.repo.adjudicacion(licitacion_id) is not None:
        raise invitados.LicitacionCerrada(
            f"La licitación {licitacion_id} está adjudicada: la cotización vigente de cada "
            "oferente ya no cambia.")


# --- historial ---------------------------------------------------------------------------

def _de_carpeta(servicio: Servicio, licitacion_id: str, clave: str) -> Cotizacion | None:
    base = servicio.resultado_base(licitacion_id)
    return next((c for c in base.cotizaciones if clave_oferente(c.oferente) == clave), None)


def _subida_actual(servicio: Servicio, licitacion_id: str, clave: str) -> Mapping | None:
    return next((d for d in servicio.repo.cotizaciones_subidas(licitacion_id)
                 if clave_oferente(d["recepcion"]["oferente"]) == clave), None)


def _version(numero: int, origen: str, cot: Mapping[str, Any], ronda: int | None = None,
             creado_en: str | None = None, fuera_de_plazo: bool = False) -> Json:
    rec = cot.get("recepcion") or {}
    return {"numero": numero, "origen": origen, "ronda": ronda,
            "creado_en": creado_en or rec.get("recibido_en") or ahora_iso(),
            "archivo": rec.get("archivo"), "fuera_de_plazo": fuera_de_plazo,
            "cotizacion": dict(cot), "guardada": origen != "demo"}


def historial(servicio: Servicio, licitacion_id: str, clave: str) -> list[Json]:
    """Todas las versiones del oferente, por número (la demo v1 y la subida antigua, armadas)."""
    demo = _de_carpeta(servicio, licitacion_id, clave)
    previas = [_version(1, "demo", demo.model_dump(mode="json"))] if demo else []
    guardadas = [{**dict(v), "guardada": True}
                 for v in servicio.repo.versiones_cotizacion(licitacion_id, clave)]
    if not guardadas:
        antigua = _subida_actual(servicio, licitacion_id, clave)
        if antigua is not None:
            guardadas = [{**_version(len(previas) + 1, "subida", antigua), "guardada": False}]
    return previas + guardadas


def _numero_vigente(servicio: Servicio, licitacion_id: str, clave: str,
                    versiones: Sequence[Json]) -> int | None:
    if not versiones:
        return None
    elegida = servicio.repo.version_vigente(licitacion_id, clave)
    numeros = {v["numero"] for v in versiones}
    return elegida if elegida in numeros else versiones[-1]["numero"]


def _asegurar_guardadas(servicio: Servicio, licitacion_id: str, clave: str,
                        versiones: Sequence[Json]) -> None:
    for v in versiones:
        if not v["guardada"] and v["origen"] != "demo":
            servicio.repo.guardar_version_cotizacion(licitacion_id, clave, v["numero"],
                                                     _sin_marcas(v))


def _sin_marcas(v: Mapping[str, Any]) -> Json:
    return {k: val for k, val in v.items() if k not in ("guardada", "numero")}


def registrar(servicio: Servicio, licitacion_id: str, cot: Cotizacion,
              origen: Origen = "subida") -> Json:
    """Guarda la cotización como versión nueva y la deja vigente.

    Devuelve `{reemplazada, version, version_anterior, ronda}`: `reemplazada` es True si ya
    había una cotización de ese oferente (de la carpeta o subida), igual que siempre."""
    if origen not in ORIGENES:
        raise ValueError(f"Origen de cotización desconocido: {origen}")
    invitados.exigir_abierta(servicio, licitacion_id)  # web, correo o ronda: misma regla (409)
    clave = clave_oferente(cot.oferente)
    ya_estaba = any(clave_oferente(c.oferente) == clave
                    for c in servicio.resultado(licitacion_id).cotizaciones)
    versiones = historial(servicio, licitacion_id, clave)
    anterior = _numero_vigente(servicio, licitacion_id, clave, versiones)
    _asegurar_guardadas(servicio, licitacion_id, clave, versiones)
    ronda = rondas.abierta_para(servicio.repo, licitacion_id, clave)
    numero = max((v["numero"] for v in versiones), default=0) + 1
    datos = cot.model_dump(mode="json")
    nueva = _version(numero, origen, datos, ronda["numero"] if ronda else None,
                     ahora_iso(), rondas.fuera_de_plazo(ronda) if ronda else False)
    servicio.repo.guardar_version_cotizacion(licitacion_id, clave, numero, _sin_marcas(nueva))
    servicio.repo.guardar_cotizacion_subida(
        licitacion_id, clave, {**datos, origen_publico.CLAVE: origen_publico.de_version(origen)})
    servicio.repo.marcar_version_vigente(licitacion_id, clave, numero)
    return {"reemplazada": ya_estaba, "version": numero, "version_anterior": anterior,
            "ronda": nueva["ronda"]}


def numero_vigente(servicio: Servicio, licitacion_id: str, oferente: str) -> int | None:
    clave = clave_oferente(oferente)
    return _numero_vigente(servicio, licitacion_id, clave,
                           historial(servicio, licitacion_id, clave))


def resumen_oferentes(servicio: Servicio, licitacion_id: str) -> list[Json] | None:
    """`versiones_por_oferente` del detalle y del ranking: por cada oferente que cotizó,
    `{oferente, oferente_corto, n_versiones, vigente}` (así el front no pide una vez por
    oferente). None si no se pudo leer (no frena la respuesta que lo lleva)."""
    try:
        filas = []
        for c in servicio.resultado(licitacion_id).cotizaciones:
            clave = clave_oferente(c.oferente)
            versiones = historial(servicio, licitacion_id, clave)
            filas.append({"oferente": c.oferente, "oferente_corto": c.recepcion.corto,
                          "n_versiones": len(versiones),
                          "vigente": _numero_vigente(servicio, licitacion_id, clave,
                                                     versiones)})
        return filas
    except Exception:
        logger.warning("No se pudieron resumir las versiones de %s", licitacion_id,
                       exc_info=True)
        return None


# --- consulta y vuelta atrás -----------------------------------------------------------------

def _ubicar(servicio: Servicio, licitacion_id: str, oferente: str) -> tuple[str, list[Json]]:
    """(clave, versiones). Acepta el nombre (sin importar mayúsculas ni tildes) o el corto."""
    r = servicio.resultado(licitacion_id)
    buscado = clave_oferente(oferente)
    cot = next((c for c in r.cotizaciones if buscado in (clave_oferente(c.oferente),
                                                         clave_oferente(c.recepcion.corto))),
               None)
    clave = clave_oferente(cot.oferente) if cot else buscado
    versiones = historial(servicio, licitacion_id, clave)
    if not versiones:
        raise VersionNoEncontrada(f"{oferente} no cotizó en {licitacion_id}")
    return clave, versiones


def _resumen(v: Mapping[str, Any], vigente: int | None) -> Json:
    cot = v["cotizacion"]
    partidas = sum(1 for l in cot.get("lineas") or ()
                   if (l.get("cruda") or {}).get("tipo") in PARTIDAS)
    return {"numero": v["numero"], "origen": v["origen"], "ronda": v.get("ronda"),
            "creado_en": v["creado_en"], "archivo": v.get("archivo"),
            "fuera_de_plazo": bool(v.get("fuera_de_plazo")),
            "neto_ofertado": cot.get("neto_ofertado"),
            "total_declarado": cot.get("total_declarado"), "partidas": partidas,
            "vigente": v["numero"] == vigente}


def listar(servicio: Servicio, licitacion_id: str, oferente: str) -> Json:
    clave, versiones = _ubicar(servicio, licitacion_id, oferente)
    vigente = _numero_vigente(servicio, licitacion_id, clave, versiones)
    nombre = versiones[-1]["cotizacion"]["recepcion"]["oferente"]
    return {"licitacion_id": licitacion_id, "oferente": nombre, "vigente": vigente,
            "versiones": [_resumen(v, vigente) for v in versiones]}


def _elegir(versiones: Sequence[Json], numero: int) -> Json:
    v = next((x for x in versiones if x["numero"] == numero), None)
    if v is None:
        disponibles = ", ".join(f"v{x['numero']}" for x in versiones)
        raise VersionNoEncontrada(f"No existe la versión {numero} (hay {disponibles})")
    return v


def volver(servicio: Servicio, licitacion_id: str, oferente: str, numero: int) -> Json:
    """Deja vigente una versión anterior (o posterior). El ranking se recalcula solo."""
    clave, versiones = _ubicar(servicio, licitacion_id, oferente)
    elegida = _elegir(versiones, numero)
    exigir_no_adjudicada(servicio, licitacion_id)
    anterior = _numero_vigente(servicio, licitacion_id, clave, versiones)
    _asegurar_guardadas(servicio, licitacion_id, clave, versiones)
    if elegida["origen"] == "demo":
        servicio.repo.borrar_cotizacion_subida(licitacion_id, clave)
    else:
        servicio.repo.guardar_cotizacion_subida(licitacion_id, clave, elegida["cotizacion"])
    servicio.repo.marcar_version_vigente(licitacion_id, clave, numero)
    return {**listar(servicio, licitacion_id, oferente), "vigente_anterior": anterior}


# --- diff por código ----------------------------------------------------------------------------

def _agregar(cot: Cotizacion) -> dict[str, Json]:
    """Partidas de la cotización sumadas por código (o por texto si no tienen código)."""
    filas: dict[str, Json] = {}
    for l in cot.lineas:
        if l.cruda.tipo not in PARTIDAS:
            continue
        clave = l.codigo or f"texto:{normalizar_texto(l.cruda.descripcion)}"
        cantidad = l.cruda.cantidad
        total = l.cruda.total if l.cruda.total is not None else (
            l.cruda.pu * cantidad if l.cruda.pu is not None and cantidad is not None else None)
        previa = filas.get(clave, {"codigo": l.codigo, "descripcion": l.cruda.descripcion,
                                   "unidad": l.unidad or l.cruda.unidad, "cantidad": None,
                                   "total": None, "pu": l.cruda.pu})
        filas = {**filas, clave: {
            **previa,
            "cantidad": _sumar(previa["cantidad"], cantidad),
            "total": _sumar(previa["total"], total)}}
    return {k: {**f, "pu": _pu(f)} for k, f in filas.items()}


def _sumar(a: float | None, b: float | None) -> float | None:
    return b if a is None else (a if b is None else a + b)


def _pu(f: Mapping[str, Any]) -> float | None:
    if f["total"] is not None and f["cantidad"]:
        return round(f["total"] / f["cantidad"], 2)
    return f["pu"]


def _distinto(a: float | None, b: float | None, tolerancia: float) -> bool:
    if a is None or b is None:
        return (a is None) != (b is None)
    return abs(a - b) > tolerancia


def _resta(a: float | None, b: float | None) -> float | None:
    return None if a is None or b is None else round(b - a, 2)


def _pct(a: float | None, b: float | None) -> float | None:
    return None if not a or b is None else round((b - a) / a * 100, 1)


def _fila_diff(clave: str, de: Json | None, a: Json | None,
               nombres: Mapping[str, str]) -> Json | None:
    ref = a or de or {}
    if de is None:
        cambio = "agregada"
    elif a is None:
        cambio = "quitada"
    elif (_distinto(de["cantidad"], a["cantidad"], TOLERANCIA_CANTIDAD)
          or _distinto(de["pu"], a["pu"], TOLERANCIA_CLP)
          or _distinto(de["total"], a["total"], TOLERANCIA_CLP)):
        cambio = "modificada"
    else:
        return None
    de, a = de or {}, a or {}
    return {"codigo": ref.get("codigo"), "partida": nombres.get(ref.get("codigo") or ""),
            "descripcion": ref.get("descripcion"), "unidad": ref.get("unidad"),
            "cambio": cambio,
            "cantidad_de": de.get("cantidad"), "cantidad_a": a.get("cantidad"),
            "diferencia_cantidad": _resta(de.get("cantidad"), a.get("cantidad")),
            "pu_de": de.get("pu"), "pu_a": a.get("pu"),
            "diferencia_pu_pct": _pct(de.get("pu"), a.get("pu")),
            "total_de": de.get("total"), "total_a": a.get("total"),
            "diferencia_total_clp": _resta(de.get("total"), a.get("total"))}


def _con_version(servicio: Servicio, licitacion_id: str, clave: str,
                 version: Mapping[str, Any]) -> Resultado:
    """La licitación como sería con esa versión del oferente vigente (el resto, igual)."""
    base = servicio.resultado_base(licitacion_id)
    subidas = [Cotizacion.model_validate(d) for d in servicio.repo.cotizaciones_subidas(
        licitacion_id) if clave_oferente(d["recepcion"]["oferente"]) != clave]
    if version["origen"] != "demo":
        subidas = [*subidas, Cotizacion.model_validate(version["cotizacion"])]
    nuevas = {clave_oferente(c.oferente) for c in subidas}
    previas = tuple(c for c in base.cotizaciones if clave_oferente(c.oferente) not in nuevas)
    return armar(base.licitacion, (*previas, *subidas), base.itemizado, servicio.recursos,
                 base.uf)


def _clave_hallazgo(a: Alerta) -> tuple[str, str]:
    return a.tipo.value, a.codigo or normalizar_texto(a.texto_original or "")


def _hallazgo(a: Alerta, nombres: Mapping[str, str]) -> Json:
    return {"id": a.id, "tipo": a.tipo.value, "codigo": a.codigo,
            "partida": nombres.get(a.codigo or ""), "texto_original": a.texto_original,
            "diferencia_clp": a.diferencia_clp}


def _hallazgos(servicio: Servicio, licitacion_id: str, clave: str, de: Json, a: Json) -> Json:
    def de_oferente(v: Json) -> dict[tuple[str, str], Alerta]:
        r = _con_version(servicio, licitacion_id, clave, v)
        return {_clave_hallazgo(x): x for x in r.alertas if clave_oferente(x.oferente) == clave}

    try:
        antes, despues = de_oferente(de), de_oferente(a)
    except Exception:  # el diff de partidas vale igual aunque no se puedan recalcular
        logger.warning("No se pudieron recalcular los hallazgos del diff", exc_info=True)
        return {"resueltos": [], "aparecidos": [], "se_mantienen": None,
                "aviso": "No se pudieron recalcular los hallazgos de ambas versiones."}
    nombres = servicio.resultado_base(licitacion_id).nombres_partidas
    return {"resueltos": [_hallazgo(x, nombres) for k, x in antes.items() if k not in despues],
            "aparecidos": [_hallazgo(x, nombres) for k, x in despues.items() if k not in antes],
            "se_mantienen": sum(1 for k in antes if k in despues)}


def _cabecera(v: Mapping[str, Any]) -> Json:
    return {"numero": v["numero"], "origen": v["origen"], "ronda": v.get("ronda"),
            "creado_en": v["creado_en"], "archivo": v.get("archivo"),
            "neto_ofertado": v["cotizacion"].get("neto_ofertado")}


def diff(servicio: Servicio, licitacion_id: str, oferente: str, de: int | None = None,
         a: int | None = None) -> Json:
    """Diferencias entre dos versiones. Por omisión: la vigente contra la anterior a ella."""
    clave, versiones = _ubicar(servicio, licitacion_id, oferente)
    if a is None:
        a = _numero_vigente(servicio, licitacion_id, clave, versiones)
    if de is None:
        de = max((v["numero"] for v in versiones if v["numero"] < a), default=None)
        if de is None:
            raise VersionNoEncontrada(f"{oferente} tiene una sola versión: no hay con qué "
                                      "comparar")
    v_de, v_a = _elegir(versiones, de), _elegir(versiones, a)
    filas_de = _agregar(Cotizacion.model_validate(v_de["cotizacion"]))
    filas_a = _agregar(Cotizacion.model_validate(v_a["cotizacion"]))
    nombres = servicio.resultado_base(licitacion_id).nombres_partidas
    partidas = [f for k in (*filas_de, *(k for k in filas_a if k not in filas_de))
                if (f := _fila_diff(k, filas_de.get(k), filas_a.get(k), nombres)) is not None]
    conteo = {c: sum(1 for f in partidas if f["cambio"] == c)
              for c in ("agregada", "quitada", "modificada")}
    neto_de, neto_a = v_de["cotizacion"].get("neto_ofertado"), v_a["cotizacion"].get(
        "neto_ofertado")
    return {"licitacion_id": licitacion_id,
            "oferente": v_a["cotizacion"]["recepcion"]["oferente"],
            "de": _cabecera(v_de), "a": _cabecera(v_a),
            "total": {"de": neto_de, "a": neto_a, "diferencia_clp": _resta(neto_de, neto_a),
                      "diferencia_pct": _pct(neto_de, neto_a)},
            "resumen": {"agregadas": conteo["agregada"], "quitadas": conteo["quitada"],
                        "modificadas": conteo["modificada"],
                        "sin_cambio": len(set(filas_de) & set(filas_a)) - conteo["modificada"]},
            "partidas": partidas,
            "hallazgos": _hallazgos(servicio, licitacion_id, clave, v_de, v_a)}
