#!/usr/bin/env python3
"""Valida cad/data/zonas y cad/data/lotes/lotes-ejemplo.json.

- Que todos los .json/.geojson de zonas/ y lotes/ se puedan leer.
- Que cada lote tenga polígono antihorario sin repetir el primer punto.
- Que el `centro` de cada lote (y las cuatro esquinas del lote, puesto con el
  frente al sur y centrado en `centro`) caiga en la zona que nombra, en el
  GeoJSON cacheado, y que esa zona permita vivienda.
- Con --geoide, además consulta el punto en geoide.minvu.cl.
- Imprime los parámetros de la zona y las cuentas de COS, CC y densidad de la
  VIT de referencia (huella 66,42 m², 169,26 m², 12 habitantes).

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
HUELLA_M2, EDIFICADO_M2, HABITANTES = 8.2 * 8.1, 169.26, 12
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


def esquinas(centro, pol):
    xs, ys = [p[0] for p in pol], [p[1] for p in pol]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    kx = R * math.cos(math.radians(centro["lat"])) * math.pi / 180
    ky = R * math.pi / 180
    return [(centro["lon"] + (x - cx) / kx, centro["lat"] + (y - cy) / ky) for x, y in pol]


SERVICIOS = {
    "lo-barnechea": "IPT/PRC_RM_Norte/MapServer/13",
    "el-quisco": "IPT/PRC_Valparaíso/MapServer/56",
    "puerto-varas": "IPT/PRC_Los_Lagos/MapServer/13",
    "nueva-imperial": "IPT/PRC_Araucania/MapServer/16",
}


def zona_geoide(s, lon, lat):
    url = ("https://geoide.minvu.cl/server/rest/services/" + urllib.parse.quote(SERVICIOS[s]) + "/query?"
           + urllib.parse.urlencode({"geometry": "%s,%s" % (lon, lat), "geometryType": "esriGeometryPoint",
                                     "inSR": 4326, "spatialRel": "esriSpatialRelIntersects",
                                     "outFields": "ZONA", "returnGeometry": "false", "f": "json"}))
    with urllib.request.urlopen(url, timeout=60) as r:
        return sorted(f["attributes"]["ZONA"] for f in json.load(r).get("features", []))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Valida zonas y lotes de ejemplo")
    ap.add_argument("--geoide", action="store_true", help="consulta además cada punto en geoide")
    a = ap.parse_args(argv)
    errores = []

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

    with open(os.path.join(DATA, "lotes", "lotes-ejemplo.json"), encoding="utf-8") as fh:
        lotes = json.load(fh)["lotes"]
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
        fuera = [e for e in esquinas(c, pol) if lote["zona"] not in zonas_en(e[0], e[1], capas[s])]
        if fuera:
            errores.append("%s: %d esquina(s) del lote fuera de %s" % (lote["id"], len(fuera), lote["zona"]))
        if z is not None and z["vivienda_permitida"] is not True:
            errores.append("%s: la zona %s no tiene vivienda_permitida = true" % (lote["id"], lote["zona"]))
        if not lote.get("ficticio"):
            errores.append("%s: falta ficticio = true" % lote["id"])
        remoto = ""
        if a.geoide:
            zs = zona_geoide(s, c["lon"], c["lat"])
            remoto = " · geoide: %s" % zs
            if zs != [lote["zona"]]:
                errores.append("%s: geoide responde %s" % (lote["id"], zs))
        area = abs(area_firmada(pol))
        print("  %-18s %-8s centro en zona: %s · esquinas dentro: %s%s" % (
            lote["id"], lote["zona"], "sí" if ok else "NO", "sí" if not fuera else "NO", remoto))
        if z:
            den = HABITANTES / (area / 1e4)
            print("      lote %.0f m² · COS %.3f (máx %s) · CC %.3f (máx %s) · densidad %.0f hab/ha (máx %s) · "
                  "altura máx %s m · SDPM %s · antejardín %s · dist %s · rasante %s · agrup %s" % (
                      area, HUELLA_M2 / area, z["cos"], EDIFICADO_M2 / area, z["cc"], den,
                      z["densidad_hab_ha"], z["altura_max_m"], z["sdpm_m2"], z["antejardin_m"],
                      json.dumps(z["distanciamiento"]), json.dumps(z["rasante"]),
                      json.dumps(z["agrupamiento"], ensure_ascii=False)))

    if errores:
        print("\nERRORES:")
        for e in errores:
            print("  - " + e)
        return 1
    print("\nTodo bien.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
