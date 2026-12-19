#!/usr/bin/env python3
"""Valida cad/data/zonas y todos los lotes de cad/data/lotes/*.json (lotes-ejemplo.json y lotes-reales.json).

- Que todos los .json/.geojson de zonas/ y lotes/ se puedan leer.
- Que cada lote tenga polígono antihorario sin repetir el primer punto.
- Que el `centro` de cada lote (y los vértices del lote, con su centroide puesto
  en `centro`; los polígonos están en metros locales con x al este e y al norte)
  caiga en la zona que nombra, en el GeoJSON cacheado, y que esa zona permita
  vivienda. Un lote puesto a propósito en una zona sin vivienda lo declara con
  `"zona_sin_vivienda_a_proposito": true`.
- Lotes ficticios: `ficticio: true` y `nota_ficticio`. Lotes reales:
  `ficticio: false` con `fuente` {texto, url} de la geometría. En un lote real
  un vértice fuera de la zona es aviso (un predio real puede cruzar el límite de
  zona), no error.
- `frentes_aristas` (lotes esquina): aristas válidas, incluye `frente_arista`.
- Un lote real con `origen_local` ubica sus vértices desde ese punto (sin girar), no desde `centro` (en los
  ficticios `origen_local` es solo la ubicación ilustrativa del contexto); y un `origen: "minvu_geoide"` debe traer `escala`, `licencia` y `fecha_consulta`.
- Que ningún `id` se repita entre archivos.
- Con --geoide, además consulta el punto en geoide.minvu.cl.
- Imprime los parámetros de la zona y las cuentas de COS, CC y densidad de la
  VIT de referencia (Baumax 3 pisos: huella 7,58 × 9,17 = 69,51 m², 169,26 m²
  edificados, 3 viviendas × 2,8 habitantes = 8,4 habitantes, densidad sobre la
  superficie bruta: lote + frente × mín(ancho de calle / 2, 30 m)).

Solo biblioteca estándar, Python 3.9+.
    python3 cad/scripts/validar_lotes.py [--geoide]
"""

import argparse
import json
import math
import os
import sys
import unicodedata
import urllib.parse
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.normpath(os.path.join(AQUI, "..", "data"))
HUELLA_M2, EDIFICADO_M2, HABITANTES = 7.58 * 9.17, 169.26, 3 * 2.8
FRANJA_BRUTA_MAX_M = 30.0
R = 6371008.8


def slug(s):
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").lower()
    return "-".join(s.split())


def en_anillo(x, y, anillo):
    dentro = False
    for (x1, y1), (x2, y2) in zip(anillo, anillo[1:] + anillo[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            dentro = not dentro
    return dentro


def en_geometria(lon, lat, geom):
    polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    return any(en_anillo(lon, lat, p[0]) and not any(en_anillo(lon, lat, h) for h in p[1:]) for p in polys)


def zonas_en(lon, lat, fc):
    return {f["properties"]["zona"]: f["properties"] for f in fc["features"]
            if en_geometria(lon, lat, f["geometry"])}


def area_firmada(pol):
    return sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(pol, pol[1:] + pol[:1])) / 2


def centroide(pol):
    a = area_firmada(pol)
    cx = sum((x1 + x2) * (x1 * y2 - x2 * y1) for (x1, y1), (x2, y2) in zip(pol, pol[1:] + pol[:1])) / (6 * a)
    cy = sum((y1 + y2) * (x1 * y2 - x2 * y1) for (x1, y1), (x2, y2) in zip(pol, pol[1:] + pol[:1])) / (6 * a)
    return cx, cy


def esquinas(centro, pol, origen=None):
    """Vértices del lote en lon/lat: desde `origen` (el punto del (0, 0) del polígono) si viene, si no con el
    centroide del polígono puesto en `centro`."""
    if origen and not origen.get("rotacion_grados"):
        kx = R * math.cos(math.radians(origen["lat"])) * math.pi / 180
        ky = R * math.pi / 180
        return [(origen["lon"] + x / kx, origen["lat"] + y / ky) for x, y in pol]
    cx, cy = centroide(pol)
    kx = R * math.cos(math.radians(centro["lat"])) * math.pi / 180
    ky = R * math.pi / 180
    return [(centro["lon"] + (x - cx) / kx, centro["lat"] + (y - cy) / ky) for x, y in pol]


SERVICIOS = {
    "lo-barnechea": "IPT/PRC_RM_Norte/MapServer/13",
    "el-quisco": "IPT/PRC_Valparaíso/MapServer/56",
    "puerto-varas": "IPT/PRC_Los_Lagos/MapServer/13",
    "nueva-imperial": "IPT/PRC_Araucania/MapServer/16",
    "quilpue": "IPT/PRC_Valparaíso/MapServer/28",  # solo nombre de zona; las cifras salen de la ordenanza
}


def zona_geoide(s, lon, lat):
    url = ("https://geoide.minvu.cl/server/rest/services/" + urllib.parse.quote(SERVICIOS[s]) + "/query?"
           + urllib.parse.urlencode({"geometry": "%s,%s" % (lon, lat), "geometryType": "esriGeometryPoint",
                                     "inSR": 4326, "spatialRel": "esriSpatialRelIntersects",
                                     "outFields": "ZONA", "returnGeometry": "false", "f": "json"}))
    with urllib.request.urlopen(url, timeout=60) as r:
        return sorted(f["attributes"]["ZONA"] for f in json.load(r).get("features", []))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Valida zonas y todos los lotes")
    ap.add_argument("--geoide", action="store_true", help="consulta además cada punto en geoide")
    a = ap.parse_args(argv)
    errores, avisos = [], []

    print("Archivos:")
    for sub in ("zonas", "lotes"):
        carpeta = os.path.join(DATA, sub)
        for nombre in sorted(os.listdir(carpeta)):
            if not nombre.endswith((".json", ".geojson")):
                continue
            ruta = os.path.join(carpeta, nombre)
            try:
                with open(ruta, encoding="utf-8") as fh:
                    json.load(fh)
                estado = "ok"
            except Exception as e:  # noqa: BLE001
                estado = "NO SE LEE: %s" % e
                errores.append("%s/%s no se lee" % (sub, nombre))
            print("  %-36s %10d bytes  %s" % (sub + "/" + nombre, os.path.getsize(ruta), estado))

    lotes, vistos = [], set()
    for nombre in sorted(os.listdir(os.path.join(DATA, "lotes"))):
        if nombre.endswith(".json"):
            with open(os.path.join(DATA, "lotes", nombre), encoding="utf-8") as fh:
                for lote in json.load(fh)["lotes"]:
                    if lote["id"] in vistos:
                        errores.append("%s: id repetido (%s)" % (lote["id"], nombre))
                    vistos.add(lote["id"])
                    lotes.append(lote)
    capas = {}
    print("\nLotes:")
    for lote in lotes:
        s = slug(lote["comuna"])
        if s not in capas:
            with open(os.path.join(DATA, "zonas", s + ".geojson"), encoding="utf-8") as fh:
                capas[s] = json.load(fh)
        c = lote["centro"]
        pol = lote["poligono"]
        en = zonas_en(c["lon"], c["lat"], capas[s])
        z = en.get(lote["zona"])
        ok = z is not None
        if not ok:
            errores.append("%s: centro fuera de %s (cae en %s)" % (lote["id"], lote["zona"], sorted(en)))
        if pol[0] == pol[-1] or area_firmada(pol) <= 0:
            errores.append("%s: polígono repetido o no antihorario" % lote["id"])
        fuera = [e for e in esquinas(c, pol, lote.get("origen_local") if lote.get("ficticio") is False else None) if lote["zona"] not in zonas_en(e[0], e[1], capas[s])]
        if lote.get("origen") == "minvu_geoide":
            falta = [k for k in ("escala", "licencia", "fecha_consulta", "origen_local") if not lote.get(k)]
            if falta:
                errores.append("%s: polígono Minvu sin %s" % (lote["id"], ", ".join(falta)))
        real = lote.get("ficticio") is False
        if fuera:
            msg = "%s: %d vértice(s) del lote fuera de %s" % (lote["id"], len(fuera), lote["zona"])
            (avisos if real else errores).append(msg)
        a_proposito = lote.get("zona_sin_vivienda_a_proposito") is True
        if z is not None and z["vivienda_permitida"] is not True and not a_proposito:
            errores.append("%s: la zona %s no tiene vivienda_permitida = true" % (lote["id"], lote["zona"]))
        if a_proposito and z is not None and z["vivienda_permitida"] is True:
            errores.append("%s: dice zona sin vivienda a propósito, pero %s permite vivienda" % (lote["id"], lote["zona"]))
        if lote.get("ficticio") is True:
            if not lote.get("nota_ficticio"):
                errores.append("%s: lote ficticio sin nota_ficticio" % lote["id"])
        elif real:
            f = lote.get("fuente") or {}
            if not (f.get("texto") and f.get("url")):
                errores.append("%s: lote real (ficticio = false) sin fuente {texto, url}" % lote["id"])
        else:
            errores.append("%s: falta ficticio (true o false)" % lote["id"])
        n = len(pol)
        fa = lote.get("frente_arista", 0)
        extra = [f.get("arista") for f in (lote.get("frentes_aristas") or [])]
        if any(not isinstance(i, int) or not 0 <= i < n for i in extra):
            errores.append("%s: frentes_aristas con aristas fuera de 0..%d" % (lote["id"], n - 1))
        if extra and fa not in extra:
            errores.append("%s: frentes_aristas no incluye la frente_arista %s" % (lote["id"], fa))
        if lote.get("esquina") and len(set(extra)) < 2:
            errores.append("%s: esquina = true pero frentes_aristas tiene menos de 2 aristas" % lote["id"])
        remoto = ""
        if a.geoide:
            zs = zona_geoide(s, c["lon"], c["lat"])
            remoto = " · geoide: %s" % zs
            if zs != [lote["zona"]]:
                errores.append("%s: geoide responde %s" % (lote["id"], zs))
        area = abs(area_firmada(pol))
        print("  %-18s %-8s %s · centro en zona: %s · vértices dentro: %s%s%s" % (
            lote["id"], lote["zona"], "real" if real else "ficticio", "sí" if ok else "NO",
            "sí" if not fuera else "NO (%d)" % len(fuera), remoto,
            " · altitud %s msnm" % lote["altitud_m"] if lote.get("altitud_m") is not None else ""))
        if z:
            p0, p1 = pol[fa % n], pol[(fa + 1) % n]
            frente = math.dist(p0, p1)
            calle = lote.get("ancho_calle_m")
            bruta = area + frente * min(calle / 2, FRANJA_BRUTA_MAX_M) if calle else area
            den = HABITANTES / (bruta / 1e4)
            print("      lote %.2f m² · bruta %.2f m² · COS %.4f (máx %s) · CC %.4f (máx %s) · densidad %.2f hab/ha (máx %s) · "
                  "altura máx %s m · SDPM %s · antejardín %s · dist %s · rasante %s · agrup %s · vivienda %s" % (
                      area, bruta, HUELLA_M2 / area, z["cos"], EDIFICADO_M2 / area, z["cc"], den,
                      z["densidad_hab_ha"], z["altura_max_m"], z["sdpm_m2"], z["antejardin_m"],
                      json.dumps(z["distanciamiento"]), json.dumps(z["rasante"]),
                      json.dumps(z["agrupamiento"], ensure_ascii=False), z["vivienda_permitida"]))

    if avisos:
        print("\nAvisos:")
        for e in avisos:
            print("  - " + e)
    if errores:
        print("\nERRORES:")
        for e in errores:
            print("  - " + e)
        return 1
    print("\nTodo bien.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
