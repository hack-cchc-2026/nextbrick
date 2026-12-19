"""Puente 06 → 07: la licitación del estudio como parámetro de cada pedido.

Sin licitación, el motor usa el traspaso del proceso (`Datos.handoff()`, ver `datos.py`) y nada cambia.
Con `licitacion` (id del estudio) y `preset` (criterio de los pesos; por omisión «equilibrado»), cada pedido
usa el contexto CAD de ESA licitación: región, UF del día, pesos del mandante y precios de partidas. La
vivienda tipo y el lote se siguen eligiendo en Cady: hoy ninguna licitación nombra una vivienda tipo
(`proyecto_tipo: null` es lo normal) y las licitaciones demo son paquetes de subcontrato, no viviendas.

De dónde se lee, en este orden:

1. el estudio en este mismo proceso (`nextbrick_estudio`; en Vercel es la misma app, sin salto HTTP).
   `NEXTBRICK_CAD_HANDOFF_ESTUDIO=0` lo apaga;
2. `NEXTBRICK_CAD_HANDOFF_URL`, con `{licitacion}` y `{preset}` reemplazados (si la URL no los trae, se
   reemplaza el tramo `/licitaciones/<id>/contexto-cad` y el parámetro `preset=`);
3. el archivo de ejemplo (`handoff/`, ficticio), diciendo en `avisos` que no se pudo leer la licitación.

En 1 y 2 los códigos que el estudio no trae se completan con el archivo de ejemplo, marcados ficticios
(igual que el traspaso del proceso). Una licitación que el estudio no conoce es `LicitacionDesconocida`
(404 en la API) y un preset desconocido `PresetDesconocido` (422): nunca se cambian en silencio por otra
cosa. Si el estudio falla por otro motivo, se usa el archivo de ejemplo y se avisa.

Caché por (licitación, preset) con vida corta (`NEXTBRICK_CAD_LICITACION_TTL`, 60 s por omisión): una
licitación nunca ve los precios de otra. `inicio` vuelve a leer siempre (la adjudicación pudo cambiar recién).
"""

from __future__ import annotations

import importlib
import importlib.util
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any

from .datos import (
    ENV_HANDOFF_ESTUDIO, ENV_HANDOFF_URL, PRESET_POR_OMISION, Datos, combinar_handoff, handoff_desde_dict,
)
from .formato import NOMBRE_REGION, lista_es, normalizar_region, num_es, region_oficial
from .modelos import Handoff

ENV_TTL = "NEXTBRICK_CAD_LICITACION_TTL"
TTL_POR_OMISION_S = 60.0
MAX_EN_CACHE = 32
TIMEOUT_HTTP_S = 8.0

# La VIT con que parte Cady cuando la licitación no nombra una (la misma de cad/ejemplos y de la web).
VIT_POR_OMISION = "baumax-pequeno-condominio-3p"

# Lo mismo, corto y en la voz de Cady, para una pantalla que no deja cambiar la vivienda.
QUE_TOMO = "De ella tomo la región, la UF, los pesos y los precios."

QUE_USA_CADY = ("Cady usa de la licitación: región, UF, pesos del mandante y precios de partidas; "
                "la vivienda tipo y el lote se eligen aquí.")

_ID = re.compile(r"[A-Za-z0-9][\w.-]{0,119}")
_PRESET = re.compile(r"[\w-]{1,40}")


class LicitacionDesconocida(KeyError):
    """El estudio dice que esa licitación no existe (404 en la API)."""


class PresetDesconocido(ValueError):
    """El estudio no conoce ese criterio de pesos (422 en la API)."""


def validar_id(licitacion: Any) -> str:
    s = str(licitacion or "").strip()
    if not _ID.fullmatch(s):
        raise ValueError(f"Id de licitación inválido «{str(licitacion)[:60]}»: use letras, números, guiones o puntos.")
    return s


def validar_preset(preset: Any) -> str:
    s = str(preset or PRESET_POR_OMISION).strip()
    if not _PRESET.fullmatch(s):
        raise ValueError(f"Preset inválido «{str(preset)[:40]}»: use el nombre de un criterio del estudio "
                         "(p. ej. equilibrado, precio, cumplimiento).")
    return s


# --------------------------------------------------------------------------- la licitación leída


@dataclass
class Licitacion:
    """Lo que se sabe de la licitación, cada dato con su fuente. `None` = sin dato."""

    id: str
    preset: str
    encontrada: bool  # False: no se pudo leer y se usa el archivo de ejemplo
    fuente: str  # "estudio" (mismo proceso), "url" o "archivo"
    ruta: str | None = None  # de dónde exactamente (la misma que `fuente_precios.ruta`)
    nombre: str | None = None
    obra: str | None = None
    region: str | None = None
    comuna: str | None = None
    especialidad: str | None = None
    especialidad_fuente: str | None = None
    criterio_mandante: str | None = None
    ficticio: bool | None = None
    n_cotizaciones: int | None = None
    partidas: int | None = None
    adjudicacion_conocida: bool = False  # False: el estudio no lo informa (no es lo mismo que «sin adjudicar»)
    adjudicacion: dict[str, Any] | None = None  # {oferente, oferente_corto, fecha, preset}
    adjudicacion_fuente: str | None = None
    proyecto_tipo: dict[str, Any] | None = None
    avisos: list[str] = field(default_factory=list)
    leida: float = 0.0

    @property
    def adjudicada(self) -> bool | None:
        return (self.adjudicacion is not None) if self.adjudicacion_conocida else None

    @property
    def adjudicatario(self) -> str | None:
        return (self.adjudicacion or {}).get("oferente")


class DatosLicitacion:
    """Los datos de `base` (VIT, lotes, zonas, normativa, fichas: los mismos objetos, sin copiar) con el
    traspaso de una licitación. Va donde el motor pide `Datos`; solo cambian `handoff()` y `avisos`."""

    def __init__(self, base: Datos, handoff: Handoff | None, licitacion: Licitacion):
        self.base = base
        self._handoff_licitacion = handoff
        self.licitacion = licitacion
        self.avisos: list[str] = list(licitacion.avisos)

    def handoff(self) -> Handoff | None:
        return self._handoff_licitacion

    def resumen(self) -> dict[str, Any]:
        r = self.base.resumen()
        h = self._handoff_licitacion
        r.update({
            "handoff": h.ruta if h else None, "handoff_origen": h.origen if h else None,
            "handoff_codigos_de_respaldo": list(h.codigos_de_respaldo) if h else [],
            "precios_ficticios": bool(h and h.ficticio), "licitacion": bloque_resultado(self.licitacion),
            "avisos": list(dict.fromkeys([*r.get("avisos", []), *self.avisos])),
        })
        return r

    def __getattr__(self, nombre: str) -> Any:
        if nombre == "base":  # aún sin construir (p. ej. al copiar): no buscar en sí mismo
            raise AttributeError(nombre)
        return getattr(self.base, nombre)


# --------------------------------------------------------------------------- lectura


def _adjudicacion(d: Any) -> dict[str, Any] | None:
    """Las dos formas del estudio: la de `contexto-cad` ({oferente, oferente_corto, fecha, preset}) y la de
    `GET /licitaciones/{id}` ({licitacion, oferente, registrada_en})."""
    if not isinstance(d, dict) or not d.get("oferente"):
        return None
    return {"oferente": str(d["oferente"]), "oferente_corto": d.get("oferente_corto"),
            "fecha": d.get("fecha") or d.get("registrada_en"), "preset": d.get("preset")}


def _json(obj: Any) -> Any:
    """Lo mismo que viajaría por HTTP (el estudio devuelve tuplas y modelos donde el JSON tiene listas)."""
    return json.loads(json.dumps(obj, default=str))


def _modulo_estudio(avisos: list[str]):
    """`nextbrick_estudio.api` si está en este proceso y no se apagó; si no, None."""
    if os.environ.get(ENV_HANDOFF_ESTUDIO, "1") == "0":
        return None
    try:
        if importlib.util.find_spec("nextbrick_estudio") is None:
            return None
    except (ImportError, ValueError):  # bloqueado o a medio importar: como si no estuviera
        return None
    try:
        return importlib.import_module("nextbrick_estudio.api")
    except ImportError as e:  # el paquete está pero le faltan dependencias: se dice, y se sigue
        avisos.append(f"El módulo del estudio está en este proceso pero no se pudo importar ({type(e).__name__}: {e}).")
        return None


def _desde_estudio(mod, licitacion: str, preset: str, avisos: list[str]):
    servicio = mod.servicio_por_defecto()
    presets = list(servicio.presets()) if hasattr(servicio, "presets") else None
    if presets is not None and preset not in presets:
        raise PresetDesconocido(f"Preset desconocido «{preset}»: use uno de {', '.join(presets)}.")
    try:
        cuerpo = servicio.contexto_cad(licitacion, preset)
    except KeyError as e:  # el estudio lanza KeyError(preset) si no conoce el criterio
        if presets is None:
            raise PresetDesconocido(f"Preset desconocido «{preset}».") from e
        raise
    except LookupError as e:  # NoEncontrado
        raise LicitacionDesconocida(f"No existe la licitación «{licitacion}» en el estudio (pasos 01–06).") from e
    detalle = fila = None
    try:
        detalle = _json(servicio.licitacion(licitacion))
    except Exception as e:  # noqa: BLE001 — el detalle es secundario: sin él falta la obra y quizá la adjudicación
        avisos.append(f"No pude leer el detalle de la licitación en el estudio ({type(e).__name__}: {e}).")
    try:
        fila = next((x for x in _json(servicio.licitaciones()) if x.get("id") == licitacion), None)
    except Exception as e:  # noqa: BLE001
        avisos.append(f"No pude leer el listado de licitaciones del estudio ({type(e).__name__}: {e}).")
    return _json(cuerpo), detalle, fila, f"estudio: licitación {licitacion}, preset {preset}"


def url_contexto(plantilla: str, licitacion: str, preset: str) -> str:
    """La URL del contexto CAD de esta licitación a partir de `NEXTBRICK_CAD_HANDOFF_URL`."""
    q, p = urllib.parse.quote(licitacion, safe=""), urllib.parse.quote(preset, safe="")
    if "{licitacion}" in plantilla or "{preset}" in plantilla:
        return plantilla.replace("{licitacion}", q).replace("{preset}", p)
    url, n = re.subn(r"/licitaciones/[^/?#]+/contexto-cad", f"/licitaciones/{q}/contexto-cad", plantilla, count=1)
    if n == 0:
        raise ValueError(f"{ENV_HANDOFF_URL} no trae {{licitacion}} ni el tramo /licitaciones/<id>/contexto-cad: "
                         "no sé armar la URL para otra licitación.")
    partes = urllib.parse.urlsplit(url)
    query = [(k, v) for k, v in urllib.parse.parse_qsl(partes.query, keep_blank_values=True) if k != "preset"]
    query.append(("preset", preset))
    return urllib.parse.urlunsplit(partes._replace(query=urllib.parse.urlencode(query)))


def _get_json(url: str) -> Any:
    pedido = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "nextbrick-cad"})
    with urllib.request.urlopen(pedido, timeout=TIMEOUT_HTTP_S) as resp:  # noqa: S310 (URL dada por quien despliega)
        return json.loads(resp.read().decode("utf-8"))


def _detalle_http(e: urllib.error.HTTPError) -> str | None:
    try:
        d = json.loads(e.read().decode("utf-8")).get("detail")
        return d if isinstance(d, str) else None
    except Exception:  # noqa: BLE001
        return None


def _desde_url(plantilla: str, licitacion: str, preset: str, avisos: list[str]):
    url = url_contexto(plantilla, licitacion, preset)
    try:
        cuerpo = _get_json(url)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise LicitacionDesconocida(f"No existe la licitación «{licitacion}» en el estudio (pasos 01–06).") from e
        if e.code == 422:
            raise PresetDesconocido(_detalle_http(e) or f"Preset desconocido «{preset}».") from e
        raise
    base = url.split("/licitaciones/", 1)[0]
    detalle = fila = None
    if "adjudicacion" not in cuerpo:  # el estudio todavía no la manda en contexto-cad: se pide el detalle
        try:
            detalle = _get_json(f"{base}/licitaciones/{urllib.parse.quote(licitacion, safe='')}")
        except Exception as e:  # noqa: BLE001
            avisos.append(f"No pude leer el detalle de la licitación ({type(e).__name__}: {e}).")
    try:
        fila = next((x for x in _get_json(f"{base}/licitaciones") if x.get("id") == licitacion), None)
    except Exception as e:  # noqa: BLE001
        avisos.append(f"No pude leer el listado de licitaciones ({type(e).__name__}: {e}).")
    return cuerpo, detalle, fila, url


def _ficha(licitacion: str, preset: str, fuente: str, ruta: str, cuerpo: dict[str, Any],
           detalle: dict[str, Any] | None, fila: dict[str, Any] | None, avisos: list[str]) -> Licitacion:
    lic = cuerpo.get("licitacion") if isinstance(cuerpo.get("licitacion"), dict) else {}
    det, fil = detalle or {}, fila or {}

    def primero(*claves_y_fuentes):
        for clave in claves_y_fuentes:
            for d in (lic, det, fil):
                if d.get(clave) is not None:
                    return d[clave]
        return None

    nombre = primero("nombre")
    especialidad, esp_fuente = fil.get("especialidad"), "licitación (estudio)"
    if not especialidad and nombre:
        especialidad, esp_fuente = nombre, "nombre de la licitación (el estudio no informa una especialidad)"
    elif not especialidad:
        esp_fuente = None
    if "adjudicacion" in cuerpo:
        conocida, adj, adj_fuente = True, _adjudicacion(cuerpo["adjudicacion"]), "contexto-cad del estudio"
    elif "adjudicacion" in det:
        conocida, adj, adj_fuente = True, _adjudicacion(det["adjudicacion"]), "detalle de la licitación (GET /licitaciones/{id})"
    elif isinstance(fil.get("adjudicada"), bool):  # se sabe si está adjudicada, no a quién
        conocida, adj_fuente = True, "listado de licitaciones (sin el nombre del adjudicatario)"
        adj = {"oferente": None, "oferente_corto": None, "fecha": None, "preset": None} if fil["adjudicada"] else None
    else:
        conocida, adj, adj_fuente = False, None, None
    pt = cuerpo.get("proyecto_tipo")
    return Licitacion(
        id=licitacion, preset=preset, encontrada=True, fuente=fuente, ruta=ruta, nombre=nombre,
        obra=primero("obra"), region=normalizar_region(primero("region")), comuna=primero("comuna"),
        especialidad=especialidad, especialidad_fuente=esp_fuente, criterio_mandante=fil.get("criterio_mandante"),
        ficticio=primero("ficticio"), n_cotizaciones=primero("n_cotizaciones"), partidas=fil.get("partidas"),
        adjudicacion_conocida=conocida, adjudicacion=adj, adjudicacion_fuente=adj_fuente,
        proyecto_tipo=pt if isinstance(pt, dict) and pt else None, avisos=list(avisos),
    )


def _ficha_archivo(base: Datos, respaldo: Handoff | None, licitacion: str, preset: str,
                   avisos: list[str]) -> Licitacion:
    """Sin estudio: el archivo de ejemplo. Si es justo esa licitación, vale; si no, se dice que no se leyó."""
    lic = (respaldo.licitacion if respaldo else {}) or {}
    ruta = respaldo.ruta if respaldo else None
    if lic.get("id") == licitacion:
        return Licitacion(id=licitacion, preset=preset, encontrada=True, fuente="archivo", ruta=ruta,
                          nombre=lic.get("nombre"), region=normalizar_region(lic.get("region")),
                          comuna=lic.get("comuna"), ficticio=lic.get("ficticio"),
                          proyecto_tipo=(respaldo.proyecto_tipo or None) if respaldo else None, avisos=list(avisos))
    motivo = " ".join(avisos) or ("No hay conexión con el estudio (pasos 01–06) en este proceso ni "
                                  f"{ENV_HANDOFF_URL}.")
    ejemplo = f"el traspaso de ejemplo («{lic.get('nombre')}»)" if lic.get("nombre") else "el traspaso de ejemplo"
    aviso = (f"No pude leer la licitación «{licitacion}»: {motivo} Uso {ejemplo}: precios, UF y pesos ficticios, "
             "que no son de esta licitación.") if respaldo else (
             f"No pude leer la licitación «{licitacion}»: {motivo} Tampoco hay archivo de ejemplo: los "
             "complementos quedan sin precio.")
    return Licitacion(id=licitacion, preset=preset, encontrada=False, fuente="archivo", ruta=ruta, avisos=[aviso])


def _leer(base: Datos, licitacion: str, preset: str) -> tuple[DatosLicitacion, bool]:
    """(datos con el traspaso de la licitación, ¿se puede guardar en caché?)."""
    avisos: list[str] = []
    fallas: list[str] = []
    respaldo = base._handoff_archivo()
    fuentes = []
    mod = _modulo_estudio(avisos)
    if mod is not None:
        fuentes.append(("estudio", lambda: _desde_estudio(mod, licitacion, preset, avisos), "el estudio en este proceso"))
    plantilla = os.environ.get(ENV_HANDOFF_URL) or None
    if plantilla:
        fuentes.append(("url", lambda: _desde_url(plantilla, licitacion, preset, avisos), ENV_HANDOFF_URL))
    for origen, leer, donde in fuentes:
        try:
            cuerpo, detalle, fila, ruta = leer()
            vivo = handoff_desde_dict(cuerpo, ruta)
        except (LicitacionDesconocida, PresetDesconocido):
            raise
        except Exception as e:  # noqa: BLE001 — ErrorDatos, red, estudio caído: se prueba la siguiente y se avisa
            fallas.append(f"falló {donde} ({type(e).__name__}: {e}).")
            continue
        vivo.origen = origen
        h = combinar_handoff(vivo, respaldo)
        ficha = _ficha(licitacion, preset, origen, h.ruta or ruta, cuerpo, detalle, fila, avisos + fallas)
        return DatosLicitacion(base, h, ficha), not fallas
    ficha = _ficha_archivo(base, respaldo, licitacion, preset, avisos + [_mayus(f) for f in fallas])
    return DatosLicitacion(base, respaldo, ficha), not fallas


def _mayus(s: str) -> str:
    return s[:1].upper() + s[1:]


# --------------------------------------------------------------------------- caché


_CACHE: dict[tuple, DatosLicitacion] = {}
_CANDADO = threading.Lock()
_reloj = time.monotonic


def ttl_s() -> float:
    try:
        return max(0.0, float(os.environ.get(ENV_TTL, TTL_POR_OMISION_S)))
    except ValueError:
        return TTL_POR_OMISION_S


def limpiar_cache() -> None:
    with _CANDADO:
        _CACHE.clear()


def resolver(base: Datos, licitacion: str, preset: str | None = None, *, refrescar: bool = False) -> DatosLicitacion:
    """Los datos de `base` con el traspaso de la licitación `licitacion` y el criterio `preset`."""
    licitacion, preset = validar_id(licitacion), validar_preset(preset)
    clave = (id(base), licitacion, preset, os.environ.get(ENV_HANDOFF_URL) or None,
             os.environ.get(ENV_HANDOFF_ESTUDIO, "1"))
    ahora = _reloj()
    if not refrescar:
        with _CANDADO:
            dl = _CACHE.get(clave)
        if dl is not None and dl.base is base and ahora - dl.licitacion.leida < ttl_s():
            return dl
    dl, guardar = _leer(base, licitacion, preset)
    dl.licitacion.leida = ahora
    with _CANDADO:
        if guardar:
            _CACHE[clave] = dl
            while len(_CACHE) > MAX_EN_CACHE:
                _CACHE.pop(next(iter(_CACHE)))
        else:
            _CACHE.pop(clave, None)
    return dl


def datos_para(base: Datos, licitacion: str | None, preset: str | None = None, *, refrescar: bool = False):
    """`base` tal cual si no hay licitación (lo de siempre); si la hay, sus datos (ver `resolver`)."""
    if licitacion is None or str(licitacion).strip() == "":
        return base
    return resolver(base, licitacion, preset, refrescar=refrescar)


# --------------------------------------------------------------------------- en los resultados


def bloque_resultado(lic: Licitacion, region_lote: str | None = None) -> dict[str, Any]:
    """El bloque `licitacion` que va en cada resultado pedido con una licitación."""
    d: dict[str, Any] = {
        "id": lic.id, "nombre": lic.nombre, "region": lic.region, "comuna": lic.comuna, "preset": lic.preset,
        "adjudicada": lic.adjudicada, "adjudicatario": lic.adjudicatario, "fuente": lic.fuente,
        "encontrada": lic.encontrada,
    }
    if region_lote is not None and lic.region is not None:
        fuera = region_lote != lic.region
        d["lote_fuera_de_region"] = fuera
        if fuera:
            d["aviso_region"] = (f"El lote está en la {region_oficial(region_lote)} y la licitación en la "
                                 f"{region_oficial(lic.region)}: los precios de los complementos son los de la "
                                 f"{region_oficial(region_lote)}, no los de la licitación.")
    if lic.avisos:
        d["avisos"] = list(lic.avisos)
    return d


def licitacion_de(datos: Any) -> Licitacion | None:
    return getattr(datos, "licitacion", None) if isinstance(datos, DatosLicitacion) else None


# --------------------------------------------------------------------------- inicio de Cady


def codigos_complementos(fichas: list[dict[str, Any]]) -> set[str]:
    """Códigos NB que alguna ficha de complemento puede costear."""
    out: set[str] = set()

    def partidas(lista):
        for p in lista or []:
            if isinstance(p, dict) and p.get("codigo_nb"):
                out.add(str(p["codigo_nb"]).strip())

    for f in fichas:
        for it in (f.get("lo_que_agrega_el_lote") or {}).get("items") or []:
            partidas(it.get("partidas_nb"))
        for a in f.get("alternativas") or []:
            partidas((a.get("cuesta") or {}).get("partidas_nb"))
    return out


def _es_publico(fuentes: tuple[str, ...]) -> bool:
    return any(re.search(r"SERVIU|MINVU|p[úu]blic", f, re.IGNORECASE) for f in fuentes)


def resumen_precios(h: Handoff | None, complementos: set[str], region_licitacion: str | None) -> dict[str, Any]:
    """Cuántos precios son reales y cuántos de ejemplo, en total y en los códigos de complementos por región."""
    if h is None:
        return {"origen": None, "ruta": None, "precios": 0, "reales": 0, "reales_publicos": 0, "ficticios": 0,
                "historia_insuficiente": 0, "sin_valor": 0, "complementos": {"codigos_con_precio": 0, "por_region": {}},
                "codigos_de_respaldo": [], "frase": "No hay precios: los complementos quedan sin costo."}
    ps = h.precios
    reales = [p for p in ps if not p.ficticio]
    publicos = [p for p in reales if _es_publico(p.fuentes)]
    insuf = sum(1 for p in ps if p.historia_insuficiente)
    sin_valor = sum(1 for p in ps if p.uf_por_unidad is None)
    comp = [p for p in ps if p.codigo_nb in complementos]
    por_region: dict[str, dict[str, Any]] = {}
    for p in comp:
        r = por_region.setdefault(p.region or "sin región", {"region_nombre": NOMBRE_REGION.get(p.region or ""),
                                                             "precios": 0, "reales": 0, "ficticios": 0,
                                                             "historia_insuficiente": 0})
        r["precios"] += 1
        r["reales" if not p.ficticio else "ficticios"] += 1
        r["historia_insuficiente"] += int(p.historia_insuficiente)
    en_region = [p for p in ps if region_licitacion and p.region == region_licitacion]
    frase = (f"De {len(ps)} precios, {len(reales)} son reales ({len(publicos)} de tablas públicas SERVIU/MINVU) "
             f"y {len(ps) - len(reales)} son de ejemplo (ficticios).")
    if insuf:
        frase += f" {insuf} tienen historia insuficiente: con esos no se costea."
    return {
        "origen": h.origen, "ruta": h.ruta, "precios": len(ps), "reales": len(reales), "reales_publicos": len(publicos),
        "ficticios": len(ps) - len(reales), "historia_insuficiente": insuf, "sin_valor": sin_valor,
        "complementos": {"codigos_con_precio": len({p.codigo_nb for p in comp}),
                         "por_region": dict(sorted(por_region.items()))},
        "region_licitacion": {"region": region_licitacion, "precios": len(en_region),
                              "de_complementos": sum(1 for p in en_region if p.codigo_nb in complementos)},
        "codigos_de_respaldo": list(h.codigos_de_respaldo), "frase": frase,
    }


# Qué ficha de Cady se parece a la especialidad (solo para decirlo; ninguna regla depende de esto).
_PARECIDAS = (
    (r"sanitar|alcantarill|agua potable", "sanitario", "Conexión sanitaria"),
    (r"fundaci|hormig|obra gruesa|excavaci", "fundacion", "Fundación"),
    (r"t[ée]rmic|aislaci|envolvente|ventan", "termico", "Paquete térmico"),
)


def _relacion(lic: Licitacion, resumen: dict[str, Any]) -> dict[str, Any]:
    if not lic.encontrada:
        return {"es_proyecto_de_vivienda": None, "ficha_parecida": None,
                "frase": f"No pude leer la licitación «{lic.id}»: no sé si es un proyecto de vivienda o un paquete de "
                         f"partidas. {QUE_USA_CADY}",
                "frase_corta": "No pude leer la licitación: no sé si es un proyecto de vivienda o un paquete de partidas."}
    nombre = f"«{lic.nombre}»" + (f" ({lic.obra})" if lic.obra else "") if lic.nombre else f"«{lic.id}»"
    if lic.proyecto_tipo:
        pt = lic.proyecto_tipo
        return {"es_proyecto_de_vivienda": True, "ficha_parecida": None,
                "frase": f"La licitación {nombre} nombra la vivienda tipo «{pt.get('nombre') or pt.get('codigo_vit')}»: "
                         f"Cady parte de ella. {QUE_USA_CADY}",
                "frase_corta": f"La licitación nombra la vivienda tipo «{pt.get('nombre') or pt.get('codigo_vit')}»: parto "
                               f"de ella. {QUE_TOMO}"}
    parecida = None
    esp = lic.especialidad or ""
    for patron, fid, titulo in _PARECIDAS:
        if re.search(patron, esp, re.IGNORECASE):
            parecida = {"id": fid, "titulo": titulo}
            break
    reg = resumen.get("region_licitacion") or {}
    de_esp = f" ({esp})" if esp and esp != lic.nombre else ""  # «Sanitarias (Sanitarias)» no dice nada
    partes = [f"{nombre} es un paquete de partidas{de_esp}, no un proyecto de vivienda: la licitación no adjudicó "
              "una casa."]
    if parecida:
        partes.append(f"Se parece a la ficha «{parecida['titulo']}» de Cady, pero sus partidas son las del paquete, "
                      "no las del complemento de este lote.")
    if reg.get("precios") is not None and lic.region:
        if reg.get("de_complementos"):
            partes.append(f"De los {reg['precios']} precios de la {region_oficial(lic.region)}, {reg['de_complementos']} son de "
                          "partidas de complementos (los agrega el estudio para Cady); los demás son del paquete.")
        else:
            partes.append(f"Sus {reg['precios']} precios de la {region_oficial(lic.region)} son del paquete: ninguno es de un "
                          "complemento de vivienda.")
    partes.append(QUE_USA_CADY)
    return {"es_proyecto_de_vivienda": False, "ficha_parecida": parecida, "frase": " ".join(partes),
            "frase_corta": f"Esta licitación es un paquete de partidas{de_esp}, no un proyecto de vivienda. {QUE_TOMO}"}


def _proyecto_tipo(datos, lic: Licitacion, vit: str | None) -> tuple[dict[str, Any], str]:
    from . import servicios as S

    pt = lic.proyecto_tipo
    codigo = (pt or {}).get("codigo_vit")
    if vit is not None:
        elegido, frase = vit, "VIT elegida en Cady: «{nombre}» ({fabricante})."
        corta = "Trabajo con «{nombre}» ({fabricante})."
    elif codigo and codigo in datos.vits():
        elegido, frase = codigo, "La licitación nombra la vivienda tipo «{nombre}» ({fabricante}): Cady parte de ella."
        corta = "La licitación nombra la vivienda tipo «{nombre}» ({fabricante}): parto de ella."
    elif codigo:
        elegido = VIT_POR_OMISION
        frase = (f"La licitación nombra la vivienda tipo «{codigo}», que Cady no tiene cargada: propongo la VIT por "
                 "omisión, «{nombre}» ({fabricante}). La puedes cambiar.")
        corta = (f"La licitación nombra la vivienda tipo «{codigo}», que no tengo cargada: uso "
                 "«{nombre}» ({fabricante}).")
    else:
        elegido = VIT_POR_OMISION
        frase = ("La licitación no nombra una vivienda tipo: se elige aquí. Propongo la VIT por omisión, "
                 "«{nombre}» ({fabricante}); la puedes cambiar.")
        corta = "La licitación no nombra una vivienda tipo: uso «{nombre}» ({fabricante})."
    v = datos.vit(elegido)  # KeyError (404) si la VIT pedida no existe
    return {"de_la_licitacion": pt, "vit": S.resumen_vit(v), "elegida_por": (
        "pedido" if vit is not None else "licitacion" if elegido == codigo else "omision"),
        "frase": frase.format(nombre=v.nombre, fabricante=v.fabricante),
        "frase_corta": corta.format(nombre=v.nombre, fabricante=v.fabricante)}, elegido


def _lotes(datos, lic: Licitacion, vit_id: str, regimen: str) -> dict[str, Any]:
    from . import servicios as S

    todos = datos.lotes()
    en_region = sorted(i for i, lo in todos.items() if lic.region and lo.region_codigo == lic.region)
    otras = sorted(set(todos) - set(en_region))
    ids = en_region or sorted(todos)
    comp = S.comparar_lotes(datos, vit_id, ids, regimen=regimen)
    filas = []
    for f in comp["filas"]:
        lo = todos[f["lote"]]
        filas.append({
            "posicion": f["posicion"], "lote": f["lote"], "nombre": f["nombre"], "comuna": f["comuna"],
            "region_codigo": lo.region_codigo, "region_nombre": NOMBRE_REGION.get(lo.region_codigo or ""),
            "zona": f["zona"], "ficticio": f["ficticio"],
            "fuera_de_region": (lo.region_codigo != lic.region) if lic.region else None,
            "misma_comuna": (_norm(lo.comuna) == _norm(lic.comuna)) if lic.comuna else None,
            "semaforo": f["semaforo"], "veredicto": f["veredicto"], "titular": f.get("titular"),
            "puntaje": f["puntaje"], "costo_complementos_uf": f["costo_complementos_uf"], "fichas": f["fichas"],
        })
    if not lic.region:
        mensaje = ("No sé la región de la licitación: se muestran todos los lotes cargados, y los precios de los "
                   "complementos son los de la región de cada lote.")
    elif en_region:
        comunas = sorted({todos[i].comuna for i in en_region if todos[i].comuna})
        mensaje = (f"Hay {len(en_region)} lote{'s' if len(en_region) != 1 else ''} cargado{'s' if len(en_region) != 1 else ''} "
                   f"en la {region_oficial(lic.region)}" + (f", en {lista_es(list(comunas))}" if comunas else "") + ".")
        if lic.comuna and not any(x["misma_comuna"] for x in filas):
            mensaje += f" Ninguno en {lic.comuna}, la comuna de la licitación."
        if otras:
            mensaje += (f" Hay {len(otras)} más en otras regiones: no se mezclan aquí.")
    else:
        mensaje = (f"No hay lotes cargados para la {region_oficial(lic.region)}: se muestran lotes de otras "
                   "regiones como referencia, y los precios de los complementos no corresponden a la región.")
    return {
        "region": lic.region, "region_nombre": NOMBRE_REGION.get(lic.region or ""), "hay_en_region": bool(en_region),
        "mensaje": mensaje, "regimen": regimen, "candidatos": filas,
        "lote_inicial": filas[0]["lote"] if filas else None, "otras_regiones": len(otras) if en_region else 0,
        "orden": "como /comparar: semáforo primero, puntaje con los pesos del mandante dentro de cada color",
    }


def _norm(s: Any) -> str:
    from .formato import normalizar

    return normalizar(s)


def _fecha(f: Any) -> str:
    """«2026-12-19» → «19-12-2026»; otra forma, tal cual."""
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", str(f or ""))
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else (str(f) if f else "día (sin fecha)")


def _uf(h: Handoff | None) -> dict[str, Any] | None:
    uf = (h.uf_del_dia if h else None) or None
    if not uf:
        return None
    valor = uf.get("valor_clp")
    ficticio = True if h.origen == "archivo" else uf.get("ficticio")  # el archivo de ejemplo es todo ficticio
    out = {"fecha": uf.get("fecha"), "valor_clp": valor, "fuente": uf.get("fuente"), "ficticio": ficticio}
    out["frase"] = (f"UF del {_fecha(uf.get('fecha'))}: ${num_es(valor, 2)}"
                    + (f" · fuente: {uf['fuente']}" if uf.get("fuente") else "")
                    + (" · valor de ejemplo, ficticio" if ficticio and "ficticio" not in str(uf.get("fuente")) else "")
                    + ".")
    return out


def inicio(base: Datos, licitacion: str, preset: str | None = None, *, vit: str | None = None,
           regimen: str = "general") -> dict[str, Any]:
    """Cómo abre Cady para esta licitación: la licitación (y si está adjudicada), la VIT propuesta, los lotes
    candidatos ordenados, la UF y los pesos que se usarán, y de dónde salen los precios. Siempre lee de nuevo."""
    from . import servicios as S

    S.validar_regimen(regimen)
    datos = resolver(base, licitacion, preset, refrescar=True)
    lic = datos.licitacion
    h = datos.handoff()
    pt, vit_id = _proyecto_tipo(datos, lic, vit)
    lotes = _lotes(datos, lic, vit_id, regimen)
    comp_codes = codigos_complementos(datos.fichas())
    precios = resumen_precios(h, comp_codes, lic.region)
    from .comparar import repartir_pesos

    rep = repartir_pesos(datos, None)
    if h and h.pesos_mandante:
        pesos_fuente = (f"pesos del mandante de la licitación, criterio «{lic.preset}» ({lic.fuente})"
                        if lic.encontrada and lic.fuente != "archivo" else "pesos del archivo de ejemplo (ficticios)")
    else:
        pesos_fuente = "sin pesos del mandante: pesos iguales"
    licit = {
        "id": lic.id, "nombre": lic.nombre, "obra": lic.obra, "region": lic.region,
        "region_nombre": NOMBRE_REGION.get(lic.region or ""), "comuna": lic.comuna,
        "especialidad": lic.especialidad, "especialidad_fuente": lic.especialidad_fuente,
        "ficticio": lic.ficticio, "n_cotizaciones": lic.n_cotizaciones, "partidas": lic.partidas,
        "criterio_mandante": lic.criterio_mandante, "preset": lic.preset,
        "adjudicada": lic.adjudicada, "adjudicatario": lic.adjudicatario,
        "adjudicatario_corto": (lic.adjudicacion or {}).get("oferente_corto"),
        "adjudicada_en": (lic.adjudicacion or {}).get("fecha"), "adjudicacion_fuente": lic.adjudicacion_fuente,
        "fuente": lic.fuente, "ruta": lic.ruta, "encontrada": lic.encontrada,
    }
    if lic.adjudicada is None:
        licit["adjudicacion_frase"] = "El estudio no informa si la licitación está adjudicada."
    elif lic.adjudicada:
        quien = lic.adjudicatario
        licit["adjudicacion_frase"] = (f"Adjudicada a {quien}." if quien else "Adjudicada (el estudio no dice a quién).")
    else:
        licit["adjudicacion_frase"] = "Todavía sin adjudicar."
    return S.para_personas({
        "licitacion": licit,
        "que_usa_cady": QUE_USA_CADY,
        "relacion": _relacion(lic, precios),
        "proyecto_tipo": pt,
        "lotes": lotes,
        "uf_del_dia": _uf(h),
        "pesos": {"valores": {k: round(v, 2) for k, v in rep["recibidos"].items()}, "fuente": pesos_fuente,
                  "notas": rep["notas"], "usados": {k: round(v, 2) for k, v in rep["usados"].items()},
                  "no_aplican": rep["no_aplican"], "frase": rep["frase"]},
        "fuente_precios": precios,
        "avisos": list(dict.fromkeys(datos.avisos)),
        "siguiente": {
            "verificar": {"vit": vit_id, "lote": lotes["lote_inicial"], "regimen": "ambos",
                          "licitacion": lic.id, "preset": lic.preset},
            "parametros": {"licitacion": lic.id, "preset": lic.preset},
            "nota": "Pase licitacion y preset en cada /verificar, /comparar, /emplazar/sugerir, /svg y /dxf.",
        },
    })
