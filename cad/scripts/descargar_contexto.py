#!/usr/bin/env python3
"""Descarga el entorno de cada lote desde OpenStreetMap (Overpass) y lo guarda en metros del lote.

Para que el dibujo no flote en el vacío: calles con su nombre, edificios vecinos, agua y áreas verdes
alrededor de cada lote, como vectores (no imágenes), en el MISMO marco de metros que el `poligono` del
lote. La demo no necesita red: los archivos quedan en `cad/data/contexto/<lote-id>.json` y se suben al
repositorio.

    cd cad
    uv run python scripts/descargar_contexto.py                    # todos los lotes
    uv run python scripts/descargar_contexto.py --lote el-quisco-01
    uv run python scripts/descargar_contexto.py --sin-red          # solo lo que ya está en la caché
    uv run python scripts/descargar_contexto.py --no-tocar-lotes   # no reescribe los archivos de lotes

Cortesía con Overpass: una consulta por lote, un User-Agent genérico (sin datos personales), reintentos
con espera creciente y caché de cada respuesta en `cad/.cache/overpass/` (no se sube). Si la respuesta
de un lote ya está en la caché, no se vuelve a pedir (`--forzar` la pide de nuevo).

Lee todos los archivos de `cad/data/lotes/` (`lotes-ejemplo.json`, `lotes-reales.json`, …). Dónde queda cada
lote en el mundo (se escribe en su archivo, clave `origen_local`):

- **Lotes reales** (`ficticio: false`, geometría de una vía OSM): el polígono se pasó a metros con una
  proyección local centrada en el sitio, pero el origen no quedó anotado. Se recupera bajando la misma
  vía OSM y ajustando la traslación que lleva sus vértices a los del `poligono` (el error máximo se
  informa; con coordenadas redondeadas a 1 cm da menos de 1 cm). Giro 0: x al este, y al norte.
- **Lotes reales con origen conocido** (`ficticio: false` con `origen_local` y sin vía OSM, como los polígonos
  de proyectos Minvu de geoide en `lotes-reales.json`): el origen ya viene con el lote (se calculó al pasar el
  polígono de lon/lat a metros); se usa tal cual y no se reescribe.
- **Lotes ficticios** (rectángulos inventados dentro de una zona real): no tienen un lugar real. Se les
  da una **ubicación ilustrativa**: un punto real dentro del polígono de su zona (`cad/data/zonas/`),
  con el frente paralelo a la calle real más conveniente y a medio ancho de calle de su eje (así la
  calle que dibuja el motor cae sobre la real), sin cruzar otras calles y, si se puede, sin edificios
  encima. Se marca `ubicacion_ilustrativa: true` y el dibujo lo dice («ubicación ilustrativa: lote
  ficticio»). El lote ficticio NO es un predio real. Si no hay un buen lugar, el lote queda sin contexto.

Proyección: plano tangente local sobre el elipsoide WGS84 (radios de curvatura en el origen). En 300 m
difiere de una transversal de Mercator local en menos de 1 cm.

Datos © colaboradores de OpenStreetMap, licencia ODbL 1.0 (https://www.openstreetmap.org/copyright).
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from shapely import affinity
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box, mapping, shape
from shapely.ops import unary_union

AQUI = Path(__file__).resolve().parent
CAD = AQUI.parent
CARPETA_LOTES = CAD / "data" / "lotes"
ZONAS = CAD / "data" / "zonas"
SALIDA = CAD / "data" / "contexto"
CACHE = CAD / ".cache" / "overpass"

SERVIDORES = ("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter")
USER_AGENT = "nextbrick-cad-contexto/0.1 (demo de hackathon; contexto vectorial de lotes)"
RADIO_M = 120.0  # entorno alrededor del lote
RADIO_BUSQUEDA_M = 150.0  # lotes ficticios: dónde buscar la ubicación ilustrativa, desde su `centro`
LICENCIA = "© colaboradores de OpenStreetMap (ODbL)"
LICENCIA_URL = "https://www.openstreetmap.org/copyright"

# Calles que se dibujan (sin veredas, senderos ni escaleras: ensucian el dibujo)
CALLES = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street",
          "service", "pedestrian", "road", "motorway_link", "trunk_link", "primary_link", "secondary_link",
          "tertiary_link", "track"}
ANCHO_DEFECTO = {"motorway": 16.0, "trunk": 14.0, "primary": 14.0, "secondary": 12.0, "tertiary": 10.0,
                 "unclassified": 8.0, "residential": 8.0, "road": 8.0, "living_street": 6.0, "service": 5.0,
                 "pedestrian": 5.0, "track": 3.5}
# Calles donde se puede apoyar el frente de un lote ficticio
CALLES_FRENTE = {"primary", "secondary", "tertiary", "unclassified", "residential", "living_street", "road"}
VERDE = {"park", "garden", "playground", "pitch", "recreation_ground", "village_green", "grass", "meadow",
         "forest", "wood", "scrub"}
ALTURA_PISO_M = 3.0  # altura supuesta por piso cuando OSM trae building:levels y no height

# --------------------------------------------------------------------------- proyección local

_A = 6378137.0
_F = 1 / 298.257223563
_E2 = _F * (2 - _F)


def _radios(lat: float) -> tuple[float, float]:
    s = math.sin(math.radians(lat))
    w = 1 - _E2 * s * s
    return _A / math.sqrt(w), _A * (1 - _E2) / w ** 1.5  # N (primer vertical), M (meridiano)


class Proyeccion:
    """lon/lat ↔ metros (este, norte) en un plano tangente en (lon0, lat0)."""

    def __init__(self, lon0: float, lat0: float):
        self.lon0, self.lat0 = lon0, lat0
        n, m = _radios(lat0)
        self.kx = math.radians(1) * n * math.cos(math.radians(lat0))
        self.ky = math.radians(1) * m

    def a_m(self, lon: float, lat: float) -> tuple[float, float]:
        return (lon - self.lon0) * self.kx, (lat - self.lat0) * self.ky

    def a_geo(self, x: float, y: float) -> tuple[float, float]:
        return self.lon0 + x / self.kx, self.lat0 + y / self.ky


# --------------------------------------------------------------------------- Overpass


def _consulta(lon: float, lat: float, radio: float, via_id: int | None) -> str:
    a = f"around:{radio:.0f},{lat:.6f},{lon:.6f}"
    via = f"way({via_id});" if via_id else ""
    return (f"[out:json][timeout:90];("
            f'way({a})["highway"];'
            f'way({a})["building"];'
            f'relation({a})["building"];'
            f'way({a})["natural"~"^(water|coastline|beach|wood|scrub)$"];'
            f'way({a})["waterway"];'
            f'way({a})["leisure"~"^(park|garden|playground|pitch)$"];'
            f'way({a})["landuse"~"^(grass|meadow|forest|recreation_ground|village_green)$"];'
            f"{via});out geom;")


def pedir_overpass(consulta: str, clave: str, *, sin_red: bool, forzar: bool) -> dict:
    CACHE.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha1(consulta.encode()).hexdigest()[:12]
    ruta = CACHE / f"{clave}-{h}.json"
    if ruta.exists() and not forzar:
        return json.loads(ruta.read_text(encoding="utf-8"))
    if sin_red:
        raise RuntimeError(f"sin red y sin caché para {clave}")
    datos = urllib.parse.urlencode({"data": consulta}).encode()
    ultimo: Exception | None = None
    for intento in range(6):
        url = SERVIDORES[intento % len(SERVIDORES)]
        try:
            req = urllib.request.Request(url, data=datos, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=120) as r:
                cuerpo = json.loads(r.read().decode("utf-8"))
            if "elements" not in cuerpo:
                raise RuntimeError(f"respuesta sin elementos: {str(cuerpo)[:200]}")
            ruta.write_text(json.dumps(cuerpo, ensure_ascii=False), encoding="utf-8")
            time.sleep(2.0)  # una consulta por lote, con pausa: no apurar al servidor
            return cuerpo
        except Exception as e:  # red inestable o servidor ocupado (429/504): espera creciente
            ultimo = e
            espera = 5 * 2 ** intento
            print(f"  {clave}: {type(e).__name__}: {e} — reintento en {espera} s", file=sys.stderr)
            time.sleep(espera)
    raise RuntimeError(f"Overpass no respondió para {clave}: {ultimo}")


# --------------------------------------------------------------------------- elementos OSM → geometrías


def _num(v: str | None) -> float | None:
    if not v:
        return None
    m = re.match(r"\s*([\d]+(?:[.,]\d+)?)", v)
    return float(m.group(1).replace(",", ".")) if m else None


def _anillo(geom: list[dict], pr: Proyeccion) -> list[tuple[float, float]]:
    return [pr.a_m(g["lon"], g["lat"]) for g in geom]


def _poligono_relacion(el: dict, pr: Proyeccion):
    """Multipolígono OSM: une los tramos «outer» en anillos (los «inner» se ignoran: patios interiores)."""
    from shapely.ops import linemerge, polygonize

    tramos = [LineString(_anillo(m["geometry"], pr)) for m in el.get("members") or []
              if m.get("type") == "way" and m.get("role") in ("outer", "") and len(m.get("geometry") or []) >= 2]
    if not tramos:
        return None
    pols = list(polygonize(linemerge(tramos)))
    return unary_union(pols) if pols else None


def elementos(osm: dict, pr: Proyeccion) -> dict[str, list]:
    """Clasifica los elementos de Overpass en calles, edificios, agua y verde (metros este/norte)."""
    out: dict[str, list] = {"calles": [], "edificios": [], "agua": [], "verde": [], "vias": {}}
    for el in osm["elements"]:
        tags = el.get("tags") or {}
        if el["type"] == "way":
            out["vias"][el["id"]] = el
        geom = None
        if el["type"] == "way" and el.get("geometry"):
            pts = _anillo(el["geometry"], pr)
            cerrada = len(pts) >= 4 and el["nodes"][0] == el["nodes"][-1]
            hw = tags.get("highway")
            if hw in CALLES and not (tags.get("area") == "yes"):
                ancho = _num(tags.get("width"))
                out["calles"].append({
                    "geom": LineString(pts), "osm": f"way/{el['id']}", "highway": hw, "nombre": tags.get("name"),
                    "ancho_m": ancho or ANCHO_DEFECTO.get(hw, 6.0), "ancho_supuesto": ancho is None})
                continue
            if cerrada:
                geom = Polygon(pts)
                if not geom.is_valid:
                    geom = geom.buffer(0)
            elif tags.get("waterway") or tags.get("natural") == "coastline":
                out["agua"].append({"geom": LineString(pts), "osm": f"way/{el['id']}",
                                    "clase": tags.get("waterway") or "costa", "nombre": tags.get("name")})
                continue
        elif el["type"] == "relation" and "building" in tags:
            geom = _poligono_relacion(el, pr)
        if geom is None or geom.is_empty:
            continue
        osm_id = f"{el['type']}/{el['id']}"
        if "building" in tags and tags.get("building") not in ("no", "roof"):
            alto, niveles = _num(tags.get("height")), _num(tags.get("building:levels"))
            if alto:
                altura, supuesta = alto, False
            elif niveles:
                altura, supuesta = niveles * ALTURA_PISO_M, False
            else:
                altura, supuesta = ALTURA_PISO_M, True
            out["edificios"].append({"geom": geom, "osm": osm_id, "niveles": int(niveles) if niveles else None,
                                     "altura_m": round(altura, 2), "altura_supuesta": supuesta,
                                     "nombre": tags.get("name")})
        elif tags.get("natural") in ("water",) or tags.get("waterway") == "riverbank":
            out["agua"].append({"geom": geom, "osm": osm_id, "clase": "agua", "nombre": tags.get("name")})
        elif tags.get("natural") == "beach":
            out["agua"].append({"geom": geom, "osm": osm_id, "clase": "playa", "nombre": tags.get("name")})
        elif (tags.get("leisure") in VERDE or tags.get("landuse") in VERDE or tags.get("natural") in VERDE):
            out["verde"].append({"geom": geom, "osm": osm_id,
                                 "clase": tags.get("leisure") or tags.get("landuse") or tags.get("natural"),
                                 "nombre": tags.get("name")})
    return out


# --------------------------------------------------------------------------- lotes reales: recuperar el origen


def ajustar_origen(via: dict, poligono: list[list[float]], pr: Proyeccion) -> tuple[float, float, float]:
    """Traslación (dx, dy) que lleva la vía OSM (en metros de `pr`) al `poligono` del lote, y el error máximo.

    El polígono pudo invertirse (horario → antihorario) y empezar en otro vértice: se prueban todos."""
    pts = _anillo(via["geometry"], pr)
    if via["nodes"][0] == via["nodes"][-1]:
        pts = pts[:-1]
    mejor = None
    for q in (pts, pts[::-1]):
        if len(q) != len(poligono):
            continue
        for s in range(len(q)):
            r = q[s:] + q[:s]
            dx = sum(p[0] - a[0] for p, a in zip(poligono, r)) / len(r)
            dy = sum(p[1] - a[1] for p, a in zip(poligono, r)) / len(r)
            err = max(math.hypot(a[0] + dx - p[0], a[1] + dy - p[1]) for p, a in zip(poligono, r))
            if mejor is None or err < mejor[2]:
                mejor = (dx, dy, err)
    if mejor is None:
        raise RuntimeError(f"la vía {via['id']} tiene {len(pts)} vértices y el polígono {len(poligono)}")
    return mejor


# --------------------------------------------------------------------------- lotes ficticios: ubicación ilustrativa


def _zona_geom(lote: dict, pr: Proyeccion):
    """Polígono (en metros de `pr`) de la variante de zona del lote que contiene su `centro`."""
    lon, lat = lote["centro"]["lon"], lote["centro"]["lat"]
    for ruta in sorted(ZONAS.glob("*.geojson")):
        d = json.loads(ruta.read_text(encoding="utf-8"))
        for f in d["features"]:
            p = f["properties"]
            if p.get("zona") != lote["zona"] or (p.get("comuna") or "").lower() != (lote.get("comuna") or "").lower():
                continue
            g = shape(f["geometry"])
            if g.covers(Point(lon, lat)):
                return affinity.affine_transform(g, [pr.kx, 0, 0, pr.ky, -pr.lon0 * pr.kx, -pr.lat0 * pr.ky])
    return None


def ubicacion_ilustrativa(lote: dict, el: dict, pr: Proyeccion) -> dict | None:
    """Mejor lugar real para dibujar un lote ficticio: frente sobre una calle real, dentro de su zona.

    Prueba cada tramo de calle cercano, a cada lado y a lo largo del tramo (cada 2 m). Descarta los
    lugares que salen de la zona o que cruzan (o casi tocan) otra calle. Ordena por: menos superficie
    de edificios existentes encima, calle con nombre, y cercanía al `centro` del lote. Si ningún lugar
    deja el lote entero dentro de la zona, acepta uno con el centro adentro y al menos el 80 % del lote
    adentro (zonas angostas), y lo anota."""
    zona = _zona_geom(lote, pr)
    if zona is None:
        return None
    for min_dentro, frentes in ((1.0, CALLES_FRENTE), (0.8, CALLES_FRENTE), (0.8, CALLES_FRENTE | {"service"})):
        u = _buscar_ubicacion(lote, el, zona, min_dentro, frentes)
        if u is not None:
            return u
    return None


def _buscar_ubicacion(lote: dict, el: dict, zona, min_dentro: float, frentes: set[str]) -> dict | None:
    pol = lote["poligono"]
    w = max(p[0] for p in pol) - min(p[0] for p in pol)
    local = Polygon(pol)
    anc = lote.get("ancho_calle_m") or 8.0
    d = anc / 2  # el frente del lote queda a medio ancho de calle del eje: la calle del motor cae sobre la real
    edificios = unary_union([e["geom"] for e in el["edificios"]]) if el["edificios"] else Polygon()
    ejes = [c for c in el["calles"] if c["highway"] in CALLES]
    todas = unary_union([c["geom"] for c in ejes]) if ejes else LineString()
    candidatos = []
    for c in ejes:
        if c["highway"] not in frentes:
            continue
        coords = list(c["geom"].coords)
        for (ax, ay), (bx, by) in zip(coords, coords[1:]):
            lg = math.hypot(bx - ax, by - ay)
            if lg < w + 2.0:
                continue
            ux, uy = (bx - ax) / lg, (by - ay) / lg
            t = 1.0
            while t + w <= lg - 1.0 + 1e-9:
                for sentido in (1, -1):
                    # eje x del lote a lo largo de la calle; el interior (y > 0) a la izquierda de x
                    vx, vy = ux * sentido, uy * sentido
                    nx, ny = -vy, vx
                    t0 = t if sentido == 1 else t + w
                    ox, oy = ax + ux * t0 + nx * d, ay + uy * t0 + ny * d
                    theta = math.degrees(math.atan2(vy, vx))
                    mundo = affinity.translate(affinity.rotate(local, theta, origin=(0, 0)), ox, oy)
                    if min_dentro >= 1.0:
                        if not zona.buffer(0.5).contains(mundo):
                            continue
                        dentro = 1.0
                    else:
                        if not zona.contains(mundo.centroid):
                            continue
                        dentro = mundo.intersection(zona).area / mundo.area
                        if dentro < min_dentro:
                            continue
                    frente = LineString([(ax + ux * (t - 3), ay + uy * (t - 3)), (ax + ux * (t + w + 3), ay + uy * (t + w + 3))])
                    otras = todas.difference(frente.buffer(d + 0.5, cap_style="flat"))
                    dist_otras = mundo.distance(otras) if not otras.is_empty else 1e9
                    if dist_otras < 3.0:
                        continue  # otra calle cruza o roza el lote
                    sobre = mundo.intersection(edificios).area if not edificios.is_empty else 0.0
                    cx, cy = mundo.centroid.x, mundo.centroid.y
                    puntaje = (sobre / mundo.area * 1000.0 + (0 if c["nombre"] else 40.0)
                               + 0.05 * math.hypot(cx, cy) + (8.0 if dist_otras < 8.0 else 0.0))
                    candidatos.append((puntaje, {
                        "x0": ox, "y0": oy, "rotacion_grados": theta, "calle": c["nombre"], "calle_osm": c["osm"],
                        "sobre_edificios_m2": round(sobre, 1), "distancia_centro_m": round(math.hypot(cx, cy), 1),
                        "distancia_otras_calles_m": round(min(dist_otras, 999.0), 1),
                        "pct_en_zona": round(100 * dentro), "highway": c["highway"]}))
                t += 2.0
    if not candidatos:
        return None
    candidatos.sort(key=lambda x: x[0])
    return candidatos[0][1]


# --------------------------------------------------------------------------- escribir


def _redondear(o, dec: int = 2):
    if isinstance(o, (list, tuple)):
        if o and isinstance(o[0], (int, float)):
            return [round(float(v), dec) + 0.0 for v in o]
        return [_redondear(v, dec) for v in o]
    return o


def _feature(geom, props: dict) -> dict | None:
    if geom.is_empty:
        return None
    m = mapping(geom)
    return {"type": "Feature", "properties": props, "geometry": {"type": m["type"], "coordinates": _redondear(m["coordinates"])}}


def a_local(g, dx: float, dy: float, theta_grados: float):
    """Metros este/norte (de la proyección) → metros del lote: trasladar y girar −θ."""
    g = affinity.translate(g, -dx, -dy)
    return affinity.rotate(g, -theta_grados, origin=(0, 0)) if theta_grados else g


def armar_contexto(lote: dict, el: dict, dx: float, dy: float, theta: float, meta: dict) -> dict:
    pol_local = Polygon(lote["poligono"])
    x0, y0, x1, y1 = pol_local.bounds
    ventana = box(x0 - RADIO_M, y0 - RADIO_M, x1 + RADIO_M, y1 + RADIO_M)
    feats = []
    omitidos = 0
    for c in el["calles"]:
        g = a_local(c["geom"], dx, dy, theta).intersection(ventana)
        f = _feature(g, {"tipo": "calle", "nombre": c["nombre"], "highway": c["highway"], "ancho_m": c["ancho_m"],
                         "ancho_supuesto": c["ancho_supuesto"], "osm": c["osm"]})
        if f:
            feats.append(f)
    for e in el["edificios"]:
        g = a_local(e["geom"], dx, dy, theta)
        if not g.intersects(ventana):
            continue
        if g.intersection(pol_local).area > 1.0:
            omitidos += 1  # mapeado dentro del sitio: el motor supone el sitio libre, no se dibuja
            continue
        g = g.intersection(ventana)
        f = _feature(g, {"tipo": "edificio", "niveles": e["niveles"], "altura_m": e["altura_m"],
                         "altura_supuesta": e["altura_supuesta"], "nombre": e["nombre"], "osm": e["osm"]})
        if f:
            feats.append(f)
    for clave, tipo in (("agua", "agua"), ("verde", "verde")):
        for a in el[clave]:
            g = a_local(a["geom"], dx, dy, theta).intersection(ventana)
            if g.geom_type in ("Polygon", "MultiPolygon"):
                g = g.difference(pol_local)
            f = _feature(g, {"tipo": tipo, "clase": a["clase"], "nombre": a["nombre"], "osm": a["osm"]})
            if f:
                feats.append(f)
    orden = {"verde": 0, "agua": 1, "calle": 2, "edificio": 3}
    feats.sort(key=lambda f: (orden[f["properties"]["tipo"]], f["properties"].get("osm") or ""))
    notas = list(meta.pop("notas", []))
    if omitidos:
        notas.append(f"{omitidos} edificación(es) mapeada(s) en OSM dentro del sitio no se dibujan: el motor "
                     "supone el sitio libre.")
    n_sup = sum(1 for f in feats if f["properties"]["tipo"] == "edificio" and f["properties"]["altura_supuesta"])
    if n_sup:
        notas.append(f"{n_sup} edificio(s) sin altura en OSM: se dibujan de 1 piso ({ALTURA_PISO_M:g} m), altura supuesta.")
    return {
        "type": "FeatureCollection",
        "lote": lote["id"],
        "coordenadas": "metros del lote: el mismo marco que «poligono» del lote (data/lotes/)",
        **meta,
        "radio_m": RADIO_M,
        "fuente": {"texto": f"OpenStreetMap vía Overpass API. {LICENCIA}.", "url": LICENCIA_URL},
        "licencia": LICENCIA,
        "notas": notas,
        "features": feats,
    }


def _es(x: float, dec: int = 1) -> str:
    return f"{x:.{dec}f}".replace(".", ",")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--lote", action="append", help="solo este lote (se puede repetir)")
    ap.add_argument("--sin-red", action="store_true", help="no consultar Overpass: solo la caché")
    ap.add_argument("--forzar", action="store_true", help="volver a pedir aunque esté en la caché")
    ap.add_argument("--no-tocar-lotes", action="store_true", help="no reescribir los archivos de lotes")
    a = ap.parse_args(argv)

    hoy = dt.date.today().isoformat()
    SALIDA.mkdir(parents=True, exist_ok=True)
    resumen = []
    for ruta_lotes in sorted(CARPETA_LOTES.glob("*.json")):
        crudo = ruta_lotes.read_text(encoding="utf-8")
        datos = json.loads(crudo)
        if _un_archivo(datos, a, hoy, resumen) and not a.no_tocar_lotes:
            nuevo_txt = json.dumps(datos, ensure_ascii=False, indent=2)
            if nuevo_txt != crudo:
                ruta_lotes.write_text(nuevo_txt, encoding="utf-8")
                print(f"actualizado {ruta_lotes.relative_to(CAD)} (origen_local)")
    print("\nResumen:")
    for lid, tipo, det in resumen:
        print(f"  {lid:<20} {tipo:<12} {det}")
    return 0


def _un_archivo(datos: dict, a: argparse.Namespace, hoy: str, resumen: list) -> bool:
    """Descarga el entorno de los lotes de un archivo. Devuelve True si cambió el `origen_local` de alguno."""
    tocado = False
    for lote in datos["lotes"]:
        lid = lote["id"]
        if a.lote and lid not in a.lote:
            continue
        real = not lote.get("ficticio", True)
        via_id = None
        if real:
            m = re.search(r"/way/(\d+)", (lote.get("fuente") or {}).get("url") or "")
            via_id = int(m.group(1)) if m else None
        conocido = lote.get("origen_local") if real and via_id is None else None
        if real and via_id is None and not conocido:
            print(f"{lid}: SIN CONTEXTO (lote real sin vía OSM ni origen_local)")
            resumen.append((lid, "sin contexto", "sin vía OSM ni origen_local"))
            continue
        lon, lat = lote["centro"]["lon"], lote["centro"]["lat"]
        pol = Polygon(lote["poligono"])
        semi = math.hypot(*(pol.bounds[2] - pol.bounds[0], pol.bounds[3] - pol.bounds[1])) / 2
        radio = RADIO_M + semi + (RADIO_BUSQUEDA_M if not real else 10.0)
        consulta = _consulta(lon, lat, radio, via_id)
        try:
            osm = pedir_overpass(consulta, lid, sin_red=a.sin_red, forzar=a.forzar)
        except RuntimeError as e:
            print(f"{lid}: SIN CONTEXTO ({e})")
            resumen.append((lid, "sin contexto", str(e)))
            continue
        pr = Proyeccion(lon, lat)
        el = elementos(osm, pr)
        if conocido:
            # polígono real de otra fuente (p. ej. Minvu/geoide): el origen vino con el lote, no se ajusta
            dx_l, dy_l = pr.a_m(conocido["lon"], conocido["lat"])
            theta = float(conocido.get("rotacion_grados") or 0.0)
            origen = conocido
            notas = []
            if lote.get("escala") == "conjunto":
                notas.append("Sitio de un conjunto habitacional que ya está construido: sus edificaciones mapeadas en "
                             "OSM no se dibujan, porque el motor prueba una vivienda tipo en el sitio como si estuviera "
                             "vacío.")
            meta = {"ubicacion_ilustrativa": False, "origen": {k: origen[k] for k in ("lon", "lat", "rotacion_grados")},
                    "descargado": hoy, "notas": notas}
            estado = "real, origen dado por el lote"
        elif real:
            via = el["vias"].get(via_id)
            if via is None:
                print(f"{lid}: SIN CONTEXTO (la vía {via_id} no vino en la respuesta)")
                resumen.append((lid, "sin contexto", "vía OSM no encontrada"))
                continue
            dx, dy, err = ajustar_origen(via, lote["poligono"], pr)
            # (dx, dy) lleva metros de la proyección a metros del lote: el (0, 0) del lote está en (−dx, −dy)
            olon, olat = pr.a_geo(-dx, -dy)
            theta = 0.0
            origen = {"lon": round(olon, 7), "lat": round(olat, 7), "rotacion_grados": 0.0,
                      "nota": (f"Punto geográfico del (0, 0) de «poligono». Recuperado ajustando la vía OSM "
                               f"{via_id} al polígono (error máximo {_es(err * 100)} cm). Marco: plano tangente local "
                               "WGS84, x al este, y al norte, en metros.")}
            meta = {"ubicacion_ilustrativa": False, "origen": {k: origen[k] for k in ("lon", "lat", "rotacion_grados")},
                    "descargado": hoy, "notas": []}
            dx_l, dy_l = -dx, -dy  # metros de la proyección del (0, 0) del lote
            estado = f"real, ajuste {err * 100:.1f} cm"
        else:
            u = ubicacion_ilustrativa(lote, el, pr)
            if u is None:
                print(f"{lid}: SIN CONTEXTO (no hay un lugar ilustrativo razonable dentro de la zona)")
                resumen.append((lid, "sin contexto", "sin lugar ilustrativo"))
                continue
            dx_l, dy_l, theta = u["x0"], u["y0"], u["rotacion_grados"]
            olon, olat = pr.a_geo(dx_l, dy_l)
            calle = (f"«{u['calle']}»" if u["calle"] else
                     "un camino de servicio sin nombre en OSM" if u["highway"] == "service" else "una calle sin nombre en OSM")
            origen = {"lon": round(olon, 7), "lat": round(olat, 7), "rotacion_grados": round(theta, 3),
                      "calle": u["calle"],
                      "nota": (f"Ubicación ilustrativa: el lote es ficticio y no corresponde a un predio. Se dibuja "
                               f"con su frente sobre {calle} ({u['calle_osm']}), dentro de la zona {lote['zona']}; "
                               f"{u['sobre_edificios_m2']:g} m² de edificios mapeados quedan bajo el lote"
                               + ("" if u["pct_en_zona"] >= 100 else
                                  f"; la zona es angosta: el centro del lote está en ella y el {u['pct_en_zona']} % del lote")
                               + ". "
                               f"(0, 0) del lote en este punto; eje x del lote girado {_es(theta)}° (antihorario) "
                               "respecto del este.")}
            meta = {"ubicacion_ilustrativa": True, "origen": {k: origen[k] for k in ("lon", "lat", "rotacion_grados")},
                    "descargado": hoy,
                    "notas": ["Ubicación ilustrativa: lote ficticio. El entorno es real; el lote no es un predio real."]}
            estado = (f"ilustrativa sobre {u['calle'] or 'calle sin nombre'}, {u['sobre_edificios_m2']:g} m² sobre "
                      f"edificios, a {u['distancia_centro_m']:g} m del centro")
        # metros de la proyección → metros del lote: restar el origen y girar −θ
        ctx = armar_contexto(lote, el, dx_l, dy_l, theta, meta)
        ruta = SALIDA / f"{lid}.json"
        ruta.write_text(json.dumps(ctx, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        n = {t: sum(1 for f in ctx["features"] if f["properties"]["tipo"] == t) for t in ("calle", "edificio", "agua", "verde")}
        print(f"{lid}: {estado} · {n} · {ruta.stat().st_size / 1024:.0f} KB")
        resumen.append((lid, "ilustrativa" if not real else "real", estado))
        if conocido:
            continue  # el origen ya estaba en el lote
        # anotar el origen en el lote (después de «centro»)
        tocado = True
        nuevo = {}
        for k, v in lote.items():
            if k in ("origen_local", "ubicacion_ilustrativa"):
                continue
            nuevo[k] = v
            if k == "centro":
                if not real:
                    nuevo["ubicacion_ilustrativa"] = True
                nuevo["origen_local"] = origen
        lote.clear()
        lote.update(nuevo)
    return tocado


if __name__ == "__main__":
    sys.exit(main())
