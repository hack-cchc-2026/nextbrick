#!/usr/bin/env python3
"""Descarga las zonas del plan regulador de geoide.minvu.cl y las normaliza.

Baja cuatro capas IPT de geoide (las únicas con parámetros urbanísticos:
Lo Barnechea, El Quisco, Puerto Varas, Nueva Imperial) en GeoJSON EPSG:4326,
normaliza los atributos al esquema de `cad/ESQUEMAS.md` y escribe:

    cad/data/zonas/<comuna-slug>.geojson
    cad/data/zonas/indice.json

Solo biblioteca estándar, Python 3.9+. Se puede correr las veces que sea.

    python3 cad/scripts/descargar_zonas.py                      # descarga y escribe
    python3 cad/scripts/descargar_zonas.py --guardar-crudo DIR  # guarda además lo bajado
    python3 cad/scripts/descargar_zonas.py --usar-crudo DIR     # no descarga: lee DIR
    python3 cad/scripts/descargar_zonas.py --solo el-quisco

Decisiones (detalle en cad/data/zonas/LEEME.md):
- Los polígonos con atributos idénticos se agrupan en un Feature MultiPolygon
  (una «variante» de zona). `crudo` guarda los atributos tal cual, salvo los
  propios de cada polígono: OBJECTID pasa a ser la lista de ids agrupados y se
  omiten las métricas Shape.* (área/largo en la proyección de origen).
- 0 y vacío son «sin dato» (null + observación), salvo que el plan diga que no
  se edifica («Zona No Edificable»): ahí COS y CC = 0.
- Las cifras vienen de geoide. La Ordenanza Local se usó solo para verificar:
  cuando la contradice en algo que cambia un chequeo, el valor queda null y la
  observación cita la ordenanza (ver VERIFICACION).
- La geometría se simplifica (Douglas-Peucker en metros) solo si el archivo
  supera ~3 MB; las coordenadas se redondean siempre a 6 decimales (~0,1 m).
"""

import argparse
import collections
import json
import math
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request

BASE = "https://geoide.minvu.cl/server/rest/services/"
PAGINA = 2000  # maxRecordCount del servidor
LIMITE_BYTES = 3_000_000
OBJETIVO_BYTES = 2_900_000

AQUI = os.path.dirname(os.path.abspath(__file__))
SALIDA_DEFECTO = os.path.normpath(os.path.join(AQUI, "..", "data", "zonas"))

ORD_LB = ("Ordenanza Local PRC Lo Barnechea 2025 (D.A. 970), art. 2.1.1",
          "https://lobarnechea.cl/wp-content/uploads/2025/10/ORDENANZA-LOCAL-PRC-2025.pdf")
ORD_EQ = ("Ordenanza Local PRC El Quisco (D.A. 1688, D.O. 22/05/2025), art. 15",
          "https://elquisco.cl/wp-content/uploads/2025/05/ElQuisco_Ordenanza.pdf")
ORD_PV = ("Ordenanza Local PRC Puerto Varas (Res. 44, D.O. 24/07/2025)",
          "https://www.diariooficial.interior.gob.cl/publicaciones/2025/07/24/44206/01/2668970.pdf")
ORD_NI = ("Ordenanza Local PRC Nueva Imperial (Res. 111, D.O. 26/07/2025), art. 10",
          "https://www.diariooficial.interior.gob.cl/publicaciones/2025/07/26/44208/01/2668289.pdf")

CAPAS = [
    {"slug": "lo-barnechea", "comuna": "Lo Barnechea", "region_codigo": "13",
     "servicio": "IPT/PRC_RM_Norte/MapServer/13", "ordenanza": ORD_LB},
    {"slug": "el-quisco", "comuna": "El Quisco", "region_codigo": "05",
     "servicio": "IPT/PRC_Valparaíso/MapServer/56", "ordenanza": ORD_EQ},
    {"slug": "puerto-varas", "comuna": "Puerto Varas", "region_codigo": "10",
     "servicio": "IPT/PRC_Los_Lagos/MapServer/13", "ordenanza": ORD_PV},
    {"slug": "nueva-imperial", "comuna": "Nueva Imperial", "region_codigo": "09",
     "servicio": "IPT/PRC_Araucania/MapServer/16", "ordenanza": ORD_NI},
]

# Decisión de unidades por comuna, tras revisar los valores distintos de cada
# campo y cotejar con la ordenanza. Va como primera observación de cada zona.
UNIDADES = {
    "lo-barnechea": (
        "Unidades: AMAXED en metros. El campo es entero: geoide redondea 10,5 m a 10 y 3,5 m a 4; "
        "en las zonas del D.A. 970/2025 se corrige a 10,5 y 3,5 (cotejado con la ordenanza). "
        "COS y CC son coeficientes; DEN en hab/ha (densidad bruta); ANTJ y DIST en metros; "
        "RAS en grados. geoide no trae pisos máximos."
    ),
    "el-quisco": (
        "Unidades: AMAXED en metros (10,5 / 14 / 17,5 / 21); COS y CC son coeficientes; DEN en "
        "hab/ha (densidad bruta); ANTJ en metros. El campo DIST de geoide es el «distanciamiento "
        "mínimo de adosamiento a L.O.», no la distancia a deslindes: no se usa como "
        "distanciamiento. geoide no trae RAS."
    ),
    "puerto-varas": (
        "Unidades: AMAXED en metros (7 / 7,2 / 9 / 10,5 / 12); COS y CC son coeficientes; DEN en "
        "hab/ha (densidad bruta); ANTJ en metros. geoide no trae DIST ni RAS para esta comuna."
    ),
    "nueva-imperial": (
        "Unidades: AMAXED en metros (7 / 9 / 12 / 14); COS y CC son coeficientes; DEN en hab/ha "
        "(densidad bruta); ANTJ en metros. Los parámetros son los del uso residencial (OBS de "
        "geoide; la ordenanza fija otros valores para equipamiento). geoide no trae RAS."
    ),
}

# Lo Barnechea, D.A. 970/2025: lo que la ordenanza dice y geoide no trae
# (COS y densidad vienen en 0) o trae distinto. Cotejado contra el texto de la
# ordenanza (cuadro «Normas urbanísticas de subdivisión y/o edificación» de
# cada zona). (COS, densidad bruta hab/ha, altura base)
LB_ORDENANZA = {
    "ZHE-2-DC1": ("0,1", "10", "10,5 m y 2 pisos"),
    "ZHE-2-DC2": ("0,1", "10", "10,5 m y 2 pisos"),
    "ZHE-2-DC3": ("0,1", "8", "10,5 m y 2 pisos"),
    "ZHE-2.1": ("0,35", "40", "10,5 m y 2 pisos"),
    "ZHE-2.2": ("0,4", "456", "10,5 m y 2 pisos"),
    "ZHE-3": ("0,15", "30", "10,5 m y 3 pisos"),
    "ZHE-4a": ("0,35", "40", "10,5 m y 2 pisos"),
    "ZHE-4b": ("0,5", "400", "14 m y 4 pisos"),
    "ZHE-6": ("0,4", "200", "14 m y 4 pisos"),
    "ZHP-3.1": ("0,35", "60", "10,5 m y 3 pisos"),
    "ZHP-3.2": ("0,5", "350", "10,5 m y 3 pisos"),
    "ZHP-4.2": ("0,35", "40", "10,5 m y 3 pisos"),
    "ZHP-4.3": ("0,35", "350", "10,5 m y 3 pisos"),
    "ZHP-6.2": ("0,35", None, "14 m y 4 pisos"),
    "ZHP-8": ("0,35", "300", "14 m y 4 pisos"),
    "ZHP-10": ("0,35", "420", "14 m y 4 pisos"),
    "ZM-2": ("0,4", "456", "10,5 m y 2 pisos"),
    "ZM-4.1": ("0,35", "200", "10,5 m y 3 pisos"),
    "ZM-4.2": ("0,35", "60", "10,5 m y 3 pisos"),
    "ZM-6a": ("0,5", "220", "14 m y 4 pisos"),
    "ZM-6b": ("0,5", "220", "14 m y 4 pisos"),
    "ZM-6c": ("0,35", "200", "10,5 m y 3 pisos"),
    "ZM-8": ("0,4", "300", "14 m y 4 pisos"),
    "ZEP-8": ("0,4", "300", "14 m y 4 pisos"),
    "ZEP-12": ("0,4", "420", "21 m y 6 pisos"),
    "ZERH": ("0,02", None, "3,5 m y 1 piso"),
}

# Contradicciones geoide vs. ordenanza. «anular»: parámetros que quedan null
# porque el valor de geoide está mal y cambiaría un chequeo.
VERIFICACION = {
    ("lo-barnechea", "ZM-6b"): {
        "nota": "La ordenanza fija distanciamiento 8 m; geoide trae 10 m. Se deja sin dato.",
        "anular": ["distanciamiento"]},
    ("lo-barnechea", "ZHE-3"): {
        "nota": "La ordenanza admite agrupamiento aislado, pareado y continuo; geoide trae solo «Aislado».",
        "anular": []},
    ("nueva-imperial", "ZE1"): {
        "nota": "La ordenanza PROHÍBE vivienda en ZE1 (Zona Equipamiento Deportivo); el texto de usos "
                "de geoide la permite (parece copiado de ZE2). Se deja sin dato.",
        "anular": ["vivienda_permitida"]},
    ("el-quisco", "ZR3"): {
        "nota": "La ordenanza (cuadro 70) permite vivienda en ZR3; geoide repite los usos prohibidos "
                "en ambos campos.", "anular": []},
    ("el-quisco", "ZR6"): {
        "nota": "La ordenanza (cuadro 79) permite vivienda en ZR6; en geoide los usos permitidos "
                "quedaron en el campo de prohibidos.", "anular": []},
    ("el-quisco", "ZR1"): {
        "nota": "Cotejado (cuadro 64): coinciden SDPM, COS, CC, altura, antejardín y densidad (200 hab/há "
                "bruta); distanciamiento a medianeros «OGUC».", "anular": []},
    ("puerto-varas", "ZC"): {
        "nota": "La ordenanza dice antejardín «No permitido» (se construye en la línea oficial); geoide "
                "lo deja vacío.", "anular": []},
    ("puerto-varas", "ZH4"): {
        "nota": "Cotejado (cuadro 17): altura máxima 7,2 m, densidad 200 hab/Há bruta, distanciamiento a "
                "medianeros «OGUC».", "anular": []},
    ("nueva-imperial", "ZH3"): {
        "nota": "Cotejado: SDPM 1000 m2, COS 0,5, CC 0,5, 9 m, antejardín 3 m, densidad 40 hab/Há bruta, "
                "distancia a medianeros «Aplica OGUC».", "anular": []},
}

# Campos que cambian polígono a polígono y no son normativa.
CAMPOS_POR_POLIGONO = {
    "OBJECTID", "OBJECTID_1", "Shape_Le_1", "Shape.STArea()", "Shape.STLength()",
    "Shape__Area", "Shape__Length", "SHAPE.AREA", "SHAPE.LEN",
}

PARAMETROS = [
    "vivienda_permitida", "sdpm_m2", "cos", "cc", "altura_max_m",
    "altura_max_pisos", "antejardin_m", "distanciamiento", "rasante",
    "agrupamiento", "densidad_hab_ha",
]


# --------------------------------------------------------------------------
# Descarga
# --------------------------------------------------------------------------

def url_capa(servicio):
    return BASE + urllib.parse.quote(servicio)


def pedir_json(url, params, intentos=4):
    q = url + "?" + urllib.parse.urlencode(params)
    ultimo = None
    for i in range(intentos):
        try:
            req = urllib.request.Request(q, headers={"User-Agent": "descargar_zonas/1.0"})
            with urllib.request.urlopen(req, timeout=180) as r:
                d = json.load(r)
            if isinstance(d, dict) and "error" in d:
                raise RuntimeError("geoide respondió error: %s" % d["error"])
            return d
        except Exception as e:  # red inestable: reintenta con espera
            ultimo = e
            time.sleep(2 * (i + 1))
    raise RuntimeError("no se pudo leer %s: %s" % (q, ultimo))


def descargar_capa(capa):
    url = url_capa(capa["servicio"])
    meta = pedir_json(url, {"f": "json"})
    oid = meta.get("objectIdField") or next(
        (f["name"] for f in meta.get("fields", []) if f["type"] == "esriFieldTypeOID"), "OBJECTID")
    total = pedir_json(url + "/query", {"where": "1=1", "returnCountOnly": "true", "f": "json"})["count"]
    feats, vistos, offset = [], set(), 0
    while offset < total:
        d = pedir_json(url + "/query", {
            "where": "1=1", "outFields": "*", "outSR": "4326", "f": "geojson",
            "orderByFields": oid, "resultOffset": offset, "resultRecordCount": PAGINA,
        })
        pagina = d.get("features", [])
        if not pagina:
            break
        for f in pagina:
            clave = f.get("id", f["properties"].get(oid))
            if clave in vistos:
                continue
            vistos.add(clave)
            feats.append(f)
        offset += len(pagina)
    if len(feats) != total:
        raise RuntimeError("%s: se esperaban %d registros y llegaron %d" % (capa["slug"], total, len(feats)))
    return {"type": "FeatureCollection", "features": feats}, meta


# --------------------------------------------------------------------------
# Texto y números
# --------------------------------------------------------------------------

def limpio(v):
    """Texto sin espacios sobrantes; vacío -> None. Los números pasan igual."""
    if isinstance(v, str):
        v = re.sub(r"\s+", " ", v).strip()
        return v or None
    return v


def sin_tildes(s):
    s = unicodedata.normalize("NFD", s or "")
    return "".join(c for c in s if unicodedata.category(c) != "Mn").lower()


def fmt(x):
    """Número a texto con coma decimal."""
    if x is None:
        return "—"
    if isinstance(x, float) and x.is_integer():
        x = int(x)
    return str(x).replace(".", ",")


def numero(v):
    """Número desde float/int/texto («0,3», «5», «5 m»); None si no se puede."""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    m = re.fullmatch(r"\s*(-?\d+(?:[.,]\d+)?)\s*(m|mts|metros)?\.?\s*", str(v), re.I)
    return float(m.group(1).replace(",", ".")) if m else None


def es_oguc(v):
    return v is not None and "oguc" in sin_tildes(str(v))


def articulo(v):
    m = re.search(r"\d+\.\d+\.\d+", str(v))
    return m.group(0) if m else None


# --------------------------------------------------------------------------
# Usos: ¿se permite vivienda?
# --------------------------------------------------------------------------

RES_TOKEN = re.compile(r"(?<![a-z])(residencial|recidendial|res\b\.?|re\.)")


def mencion_residencial(texto):
    """Lee la mención al uso residencial en un texto de usos.

    Devuelve (menciona, incluye_vivienda, detalle):
    - genérico («Residencial;», «RES.,», «Residencial y hospedaje») -> incluye vivienda;
    - con sublista («Residencial: hogares de acogida») -> incluye vivienda solo si la nombra;
    - «vivienda»/«viv.» en cualquier parte también cuenta.
    """
    if not texto:
        return False, False, None
    t = sin_tildes(texto)
    m = RES_TOKEN.search(t)
    if not m:
        if re.search(r"(?<![a-z])viv(ienda)?(?![a-z])", t):
            return True, True, "nombra vivienda"
        return False, False, None
    resto = t[m.end():].lstrip(" ,.")
    if resto.startswith(":") or resto.startswith("("):
        cierre = ")" if resto.startswith("(") else ";"
        sub = resto[1:]
        fin = sub.find(cierre)
        sub = sub if fin < 0 else sub[:fin]
        # la sublista termina donde empieza otra clase de uso
        sub = re.split(r"\b(?:equipamiento|equip\.|eq\.|actividad|infraestructura)", sub)[0]
        return True, bool(re.search(r"(?<![a-z])viv", sub)), sub.strip(" ,;.")
    return True, True, "genérico"


def vivienda_permitida(uperm, uproh, nom, obs, observ):
    up, pr = limpio(uperm), limpio(uproh)
    nom_n, obs_n, up_n, pr_n = sin_tildes(nom), sin_tildes(obs), sin_tildes(up), sin_tildes(pr)

    if "no edificable" in obs_n or "no edificable" in nom_n:
        observ.append("Zona no edificable según geoide: vivienda no permitida.")
        return False
    if up and pr and up == pr:
        if re.search(r"2\.1\.3[01]", up_n) and not mencion_residencial(up)[0]:
            observ.append("Usos: «%s» (artículo de la OGUC para espacio público / áreas verdes): "
                          "no admite vivienda." % up)
            return False
        observ.append("UPERM y UPROH traen el mismo texto en geoide (error de carga): "
                      "no se puede decidir si se permite vivienda.")
        return None
    if not up and pr and "revisar excepciones en usos prohibidos" in pr_n:
        observ.append("UPERM vacío y UPROH trae lo que parece la lista de usos permitidos "
                      "(columna corrida en geoide): no se puede decidir si se permite vivienda.")
        return None

    perm_menciona, perm_viv, perm_det = mencion_residencial(up)
    _, proh_viv, _ = mencion_residencial(pr)

    if perm_viv and proh_viv:
        observ.append("Los usos permitidos y los prohibidos nombran ambos la vivienda: revisar ordenanza.")
        return None
    if perm_viv:
        return True
    if proh_viv:
        return False
    if perm_menciona:
        observ.append("Uso residencial permitido solo como «%s», sin vivienda." % perm_det)
        return False
    if up:  # hay lista de usos permitidos y no incluye lo residencial
        if not pr_n.startswith("todos"):
            observ.append("La lista de usos permitidos no incluye vivienda.")
        return False
    if re.search(r"\bbnup\b|bien(es)? nacional(es)? de uso publico|zona de playa|area verde", nom_n):
        observ.append("geoide no trae usos; el nombre indica espacio público o área verde, "
                      "donde no se edifica vivienda.")
        return False
    observ.append("geoide no trae usos para esta zona: no se puede decidir si se permite vivienda.")
    return None


# --------------------------------------------------------------------------
# Parámetros
# --------------------------------------------------------------------------

AGRUP = [("aislado", r"ais?l?ado"), ("pareado", r"pareado"), ("continuo", r"continuo")]


def leer_agrupamiento(texto):
    if not texto:
        return None
    t = sin_tildes(texto)
    tipos = [k for k, rx in AGRUP if re.search(rx, t)]
    if not tipos:
        return None
    return tipos[0] if len(tipos) == 1 else tipos


def solo_agrupamiento(texto):
    """True si el texto no dice nada más que tipos de agrupamiento."""
    t = sin_tildes(texto)
    return bool(t) and bool(re.fullmatch(r"(\s*(ais?l?ado|pareado|continuo)\s*(,|-|y)?\s*)+", t))


def positivo(v, campo, observ):
    """Número > 0; 0 -> None con observación; texto ilegible -> None con observación."""
    v = limpio(v)
    n = numero(v)
    if n is None:
        if v is not None:
            observ.append("%s = «%s» no se pudo interpretar." % (campo, v))
        return None
    if n <= 0:
        observ.append("%s = %s en geoide: se trata como sin dato." % (campo, fmt(n)))
        return None
    return n


def leer_distancia(v, observ):
    """DIST: «OGUC» -> oguc; número -> metros; 0/vacío -> null."""
    v = limpio(v)
    if v is None:
        return None
    if es_oguc(v):
        if articulo(v):
            observ.append("DIST = «%s»: remite a la OGUC (art. %s)." % (v, articulo(v)))
        return {"tipo": "oguc"}
    n = positivo(v, "DIST", observ)
    return {"tipo": "valor", "metros": n} if n is not None else None


def leer_rasante(v, observ):
    v = limpio(v)
    if v is None:
        return None
    if es_oguc(v):
        if articulo(v):
            observ.append("RAS = «%s»: remite a la OGUC (art. %s)." % (v, articulo(v)))
        return {"tipo": "oguc"}
    m = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*(°|º|grados)\s*", str(v))
    if m:
        return {"tipo": "valor", "grados": float(m.group(1).replace(",", "."))}
    observ.append("RAS = «%s» no se pudo interpretar." % v)
    return None


def limpiar_nombre(nom, zona):
    nom = limpio(nom)
    if not nom:
        return None
    if zona:
        nom = re.sub(r"^(zona\s+)?%s\s*[,:\-]?\s*" % re.escape(zona), lambda m: m.group(1) or "",
                     nom, flags=re.I)
    nom = re.sub(r"^zona\s+zona\b", "Zona", nom, flags=re.I)
    return re.sub(r"\s+", " ", nom).strip(" ,") or None


def normalizar(capa, crudo, url):
    """Atributos de geoide -> properties del esquema."""
    slug = capa["slug"]
    observ = [UNIDADES[slug]]
    g = crudo.get

    zona = limpio(g("ZONA"))
    nom = limpio(g("NOM"))
    obs = limpio(g("OBS"))
    n_doc = limpio(g("N_DOC")) or limpio(g("N_DO"))
    no_edificable = "no edificable" in sin_tildes((obs or "") + " " + (nom or ""))

    viv = vivienda_permitida(g("UPERM"), g("UPROH"), nom, obs, observ)
    sdpm = positivo(g("SDPM"), "SDPM", observ)

    # COS: coeficiente entre 0 y 1. Se recupera desde OBS_COS si viene ahí.
    obs_cos = limpio(g("OBS_COS"))
    cos_n = numero(limpio(g("COS")))
    if cos_n is None and limpio(g("COS")) is None and numero(obs_cos) is not None:
        cos_n = numero(obs_cos)
        observ.append("COS vacío; se toma %s desde OBS_COS («%s», columna corrida en geoide)."
                      % (fmt(cos_n), obs_cos))
        obs_cos = None
    cos = None
    if no_edificable:
        cos = 0.0
    elif cos_n is not None:
        if cos_n == 0:
            observ.append("COS = 0 en geoide: se trata como sin dato.")
        elif cos_n > 1:
            observ.append("COS = %s no es un coeficiente válido (mayor que 1): se deja sin dato." % fmt(cos_n))
        else:
            cos = cos_n

    cc_n = numero(limpio(g("CC")))
    cc = None
    if no_edificable:
        cc = 0.0
    elif cc_n is not None:
        if cc_n == 0:
            observ.append("CC = 0 en geoide: se trata como sin dato.")
        else:
            cc = cc_n
    if no_edificable:
        observ.append("OBS dice «Zona No Edificable»: COS y CC se fijan en 0 (cero real); "
                      "los demás parámetros quedan sin dato.")

    altura = positivo(g("AMAXED"), "AMAXED", observ)
    if slug == "lo-barnechea" and n_doc == "0970" and altura in (10.0, 4.0):
        real = {10.0: 10.5, 4.0: 3.5}[altura]
        observ.append("AMAXED = %s en geoide (campo entero); la ordenanza 2025 fija %s m: se usa %s."
                      % (fmt(altura), fmt(real), fmt(real)))
        altura = real
    elif slug == "lo-barnechea" and altura is not None:
        observ.append("AMAXED viene de un campo entero: el valor real puede diferir en 0,5 m.")
    mp = re.search(r"(\d+)\s*pisos?\b", nom or "", re.I)
    if mp and slug == "lo-barnechea":
        observ.append("El «%s pisos» del nombre no es un campo de geoide y en varias zonas es el máximo "
                      "con incentivos normativos (art. 1.5.1 de la ordenanza), no la altura base: no se usa "
                      "como límite de pisos." % mp.group(1))

    antj_raw = limpio(g("ANTJ"))
    antj = None
    if es_oguc(antj_raw):
        observ.append("ANTJ = «%s»: remite a la OGUC, sin cifra; queda sin dato." % antj_raw)
    else:
        antj = positivo(antj_raw, "ANTJ", observ)

    obs_dist = limpio(g("OBS_DIST"))
    if slug == "el-quisco":
        dist = None
        if limpio(g("DIST")) is not None:
            observ.append("DIST = %s m en geoide es el «distanciamiento mínimo de adosamiento a L.O.» "
                          "de la ordenanza, no la distancia a deslindes (la ordenanza dice «OGUC», "
                          "pero geoide no lo trae): distanciamiento sin dato." % fmt(numero(g("DIST"))))
    else:
        dist = leer_distancia(g("DIST"), observ)
        if dist is None and limpio(g("DIST")) is None and es_oguc(obs_dist):
            dist = {"tipo": "oguc"}
            observ.append("DIST vacío; OBS_DIST dice «%s»." % obs_dist)
            obs_dist = None

    ras = leer_rasante(g("RAS"), observ)

    agru_raw = limpio(g("AGRU"))
    agru = leer_agrupamiento(agru_raw)
    if agru is None and agru_raw:
        observ.append("AGRU = «%s» no indica aislado, pareado ni continuo." % agru_raw)
    obs_amaxed = limpio(g("OBS_AMAXED"))
    if agru is None and not agru_raw:
        if solo_agrupamiento(obs_cos):
            agru = leer_agrupamiento(obs_cos)
            observ.append("AGRU vacío; se toma «%s» desde OBS_COS (columna corrida en geoide)." % obs_cos)
            obs_cos = None
        elif solo_agrupamiento(obs_amaxed):
            agru = leer_agrupamiento(obs_amaxed)
            observ.append("AGRU vacío; se toma «%s» desde OBS_AMAXED (columna corrida en geoide)." % obs_amaxed)
            obs_amaxed = None

    den = positivo(g("DEN"), "DEN", observ)

    for campo, val in (("OBS", obs), ("OBS_COS", obs_cos), ("OBS_AMAXED", obs_amaxed),
                       ("OBS_DEN", limpio(g("OBS_DEN"))), ("OBS_DIST", obs_dist)):
        if val:
            observ.append("geoide %s: «%s»" % (campo, val))

    props = {
        "comuna": capa["comuna"],
        "region_codigo": capa["region_codigo"],
        "zona": zona,
        "nombre": limpiar_nombre(nom, zona),
        "usos_permitidos_txt": limpio(g("UPERM")),
        "usos_prohibidos_txt": limpio(g("UPROH")),
        "vivienda_permitida": viv,
        "sdpm_m2": sdpm,
        "cos": cos,
        "cc": cc,
        "altura_max_m": altura,
        "altura_max_pisos": None,  # ningún campo de geoide trae pisos
        "antejardin_m": antj,
        "distanciamiento": dist,
        "rasante": ras,
        "agrupamiento": agru,
        "densidad_hab_ha": den,
        "fuente": {"texto": texto_fuente(capa, crudo), "url": url},
        "crudo": crudo,
        "observaciones": observ,
    }

    # Cotejo con la ordenanza.
    ord_txt, ord_url = capa["ordenanza"]
    if slug == "lo-barnechea" and n_doc == "0970" and zona in LB_ORDENANZA:
        c, d, h = LB_ORDENANZA[zona]
        partes = ["COS %s" % c] + (["densidad bruta máx. %s hab/ha" % d] if d else []) + ["altura %s" % h]
        observ.append("%s, cuadro de la zona: %s. geoide trae COS y DEN en 0 (sin dato); no se copian "
                      "aquí porque la fuente de este archivo es geoide. %s" % (ord_txt, " · ".join(partes), ord_url))
    elif slug == "lo-barnechea" and n_doc != "0970":
        observ.append("Zona del instrumento de 2018 (%s N° %s): no cotejada con su ordenanza."
                      % (limpio(g("T_DO")), n_doc))
    ver = VERIFICACION.get((slug, zona))
    if ver:
        observ.append("%s: %s %s" % (ord_txt, ver["nota"], ord_url))
        for k in ver["anular"]:
            props[k] = None
    return props


def texto_fuente(capa, crudo):
    t_do = limpio(crudo.get("T_DO"))
    n_doc = limpio(crudo.get("N_DOC")) or limpio(crudo.get("N_DO"))
    p_do = limpio(crudo.get("P_DO"))
    partes = ["geoide.minvu.cl %s" % capa["servicio"], "interpretación de los planos oficiales"]
    if t_do or n_doc:
        partes.append(" ".join(x for x in (t_do, ("N° %s" % n_doc) if n_doc else None) if x))
    if p_do:
        partes.append("D.O. %s" % p_do.replace("-", "/"))
    return " · ".join(partes)


# --------------------------------------------------------------------------
# Geometría
# --------------------------------------------------------------------------

R_TIERRA = 6371008.8


def poligonos_de(geom):
    if geom is None:
        return []
    if geom["type"] == "Polygon":
        return [geom["coordinates"]]
    if geom["type"] == "MultiPolygon":
        return list(geom["coordinates"])
    raise ValueError("geometría no poligonal: %s" % geom["type"])


def escala(anillo):
    lat0 = math.radians(sum(p[1] for p in anillo) / len(anillo))
    return R_TIERRA * math.cos(lat0) * math.pi / 180, R_TIERRA * math.pi / 180


def area_anillo_m2(anillo):
    kx, ky = escala(anillo)
    s = 0.0
    for (x1, y1), (x2, y2) in zip(anillo, anillo[1:] + anillo[:1]):
        s += (x1 * kx) * (y2 * ky) - (x2 * kx) * (y1 * ky)
    return s / 2.0


def area_poligono_m2(pol):
    if not pol:
        return 0.0
    return abs(area_anillo_m2(pol[0])) - sum(abs(area_anillo_m2(h)) for h in pol[1:])


def douglas_peucker(pts, tol):
    """Simplifica una lista de [x, y] en metros con tolerancia tol."""
    if len(pts) < 3:
        return pts
    marca = [False] * len(pts)
    marca[0] = marca[-1] = True
    pila = [(0, len(pts) - 1)]
    tol2 = tol * tol
    while pila:
        i, j = pila.pop()
        (ax, ay), (bx, by) = pts[i], pts[j]
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        mejor, k = -1.0, -1
        for m in range(i + 1, j):
            px, py = pts[m]
            t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
            d2 = (px - ax - t * dx) ** 2 + (py - ay - t * dy) ** 2
            if d2 > mejor:
                mejor, k = d2, m
        if mejor > tol2:
            marca[k] = True
            pila.append((i, k))
            pila.append((k, j))
    return [p for p, ok in zip(pts, marca) if ok]


def simplificar_anillo(anillo, tol):
    if len(anillo) <= 5:
        return anillo
    kx, ky = escala(anillo)
    met = [[p[0] * kx, p[1] * ky] for p in anillo]
    if met[0] == met[-1]:
        met = met[:-1]
    # Dos mitades, para que DP no colapse el anillo sobre su punto de cierre.
    mitad = len(met) // 2
    a = douglas_peucker(met[: mitad + 1], tol)
    b = douglas_peucker(met[mitad:] + [met[0]], tol)
    res = a[:-1] + b
    if len(res) < 4:
        return None
    return [[p[0] / kx, p[1] / ky] for p in res]


def redondear(anillo, dec=6):
    out = []
    for x, y in anillo:
        p = [round(x, dec), round(y, dec)]
        if not out or out[-1] != p:
            out.append(p)
    if out and out[0] != out[-1]:
        out.append(list(out[0]))
    return out


def preparar_poligonos(polys, tol, descartes=None):
    """Simplifica (si tol > 0) y redondea. Un exterior que la simplificación
    colapsa se conserva sin simplificar; si colapsa ya al redondear a ~0,1 m
    (astillas de digitalización de geoide) se descarta y se cuenta."""
    res = []
    for pol in polys:
        nuevo = []
        for idx, anillo in enumerate(pol):
            s = simplificar_anillo(anillo, tol) if tol > 0 else anillo
            s = redondear(s) if s is not None else []
            if len(s) < 4 and idx == 0:
                s = redondear(anillo)
            if len(s) < 4:
                if descartes is not None:
                    descartes["exteriores" if idx == 0 else "huecos"] += 1
                if idx == 0:
                    break
                continue
            nuevo.append(s)
        if nuevo:
            res.append(nuevo)
    return res


# --------------------------------------------------------------------------
# Agrupación por variante de zona
# --------------------------------------------------------------------------

def clave_variante(props):
    return json.dumps({k: v for k, v in props.items() if k not in CAMPOS_POR_POLIGONO},
                      sort_keys=True, ensure_ascii=False)


def comparar(a, b):
    """Parámetros normalizados en que a difiere de b."""
    return ["%s %s (en vez de %s)" % (k, json.dumps(a.get(k), ensure_ascii=False),
                                      json.dumps(b.get(k), ensure_ascii=False))
            for k in PARAMETROS if a.get(k) != b.get(k)]


def agrupar(capa, fc):
    url = url_capa(capa["servicio"])
    grupos = collections.OrderedDict()
    for f in fc["features"]:
        p = f["properties"]
        g = grupos.setdefault(clave_variante(p), {
            "crudo": {k: v for k, v in p.items() if k not in CAMPOS_POR_POLIGONO},
            "ids": [], "polys": [], "area": 0.0})
        g["ids"].append(p.get("OBJECTID_1", p.get("OBJECTID")))
        for pol in poligonos_de(f.get("geometry")):
            g["polys"].append(pol)
            g["area"] += area_poligono_m2(pol)

    variantes = []
    for g in grupos.values():
        crudo = dict(g["crudo"])
        crudo["OBJECTID"] = sorted(x for x in g["ids"] if x is not None)
        variantes.append({"props": normalizar(capa, crudo, url), "polys": g["polys"],
                          "area": g["area"], "n": len(g["ids"])})

    # Variante dominante (por área) de cada zona, y diferencias de las demás.
    por_zona = collections.defaultdict(list)
    for v in variantes:
        por_zona[v["props"]["zona"]].append(v)
    indice = []
    for zona, vs in por_zona.items():
        vs.sort(key=lambda v: -v["area"])
        dom = vs[0]
        for v in vs[1:]:
            dif = comparar(v["props"], dom["props"])
            if dif:
                v["props"]["observaciones"].append(
                    "Estos polígonos difieren del resto de la zona %s: %s." % (zona, "; ".join(dif)))
        entrada = json.loads(json.dumps(dom["props"], ensure_ascii=False))
        entrada["crudo"]["OBJECTID"] = sorted(i for v in vs for i in v["props"]["crudo"]["OBJECTID"])
        nombres = sorted({v["props"]["nombre"] for v in vs if v["props"]["nombre"]})
        if len(nombres) > 1:
            entrada["nombre"] = os.path.commonprefix(nombres).rstrip(" ,-") or dom["props"]["nombre"]
            entrada["observaciones"].append("La zona agrupa varios nombres en geoide: %s." % " | ".join(nombres))
        for v in vs[1:]:
            dif = comparar(v["props"], dom["props"])
            if dif:
                entrada["observaciones"].append("Variante en geoide (%d polígono(s), %s ha): %s." % (
                    v["n"], fmt(round(v["area"] / 1e4, 2)), "; ".join(dif)))
        indice.append(entrada)
    indice.sort(key=lambda e: str(e["zona"]))
    variantes.sort(key=lambda v: (str(v["props"]["zona"]), -v["area"]))
    return variantes, indice


def a_geojson(variantes, tol, descartes=None):
    feats = []
    for v in variantes:
        polys = preparar_poligonos(v["polys"], tol, descartes)
        geom = ({"type": "Polygon", "coordinates": polys[0]} if len(polys) == 1
                else {"type": "MultiPolygon", "coordinates": polys})
        feats.append({"type": "Feature", "properties": v["props"], "geometry": geom})
    return {"type": "FeatureCollection", "features": feats}


def serializar(fc):
    return json.dumps(fc, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


# --------------------------------------------------------------------------
# Resúmenes por consola
# --------------------------------------------------------------------------

def resumen_campos(slug, fc, limite=12):
    props = [f["properties"] for f in fc["features"]]
    if not props:
        return
    print("\n=== %s · %d polígonos · valores distintos por campo ===" % (slug, len(props)))
    campos = list(collections.OrderedDict((k, 1) for p in props for k in p))
    for k in campos:
        if k in CAMPOS_POR_POLIGONO:
            continue
        c = collections.Counter(repr(p.get(k)) for p in props)
        vals = ", ".join("%s×%d" % (v[:50], n) for v, n in c.most_common(limite))
        mas = " …(+%d)" % (len(c) - limite) if len(c) > limite else ""
        print("  %-11s %3d distintos: %s%s" % (k, len(c), vals, mas))


def resumen_normalizado(slug, variantes, indice, n_poligonos):
    print("\n=== %s · normalizado ===" % slug)
    viv = collections.Counter(json.dumps(e["vivienda_permitida"]) for e in indice)
    print("  polígonos %d · zonas distintas %d · variantes (features) %d" % (n_poligonos, len(indice), len(variantes)))
    print("  vivienda_permitida por zona: true %d · false %d · null %d"
          % (viv.get("true", 0), viv.get("false", 0), viv.get("null", 0)))
    hab = [e for e in indice if e["vivienda_permitida"]]
    print("  nulls por parámetro (zonas | zonas con vivienda permitida):")
    for k in PARAMETROS[1:]:
        print("    %-17s %3d/%d | %3d/%d" % (k, sum(e[k] is None for e in indice), len(indice),
                                            sum(e[k] is None for e in hab), len(hab)))


# --------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--salida", default=SALIDA_DEFECTO, help="carpeta de salida (cad/data/zonas)")
    ap.add_argument("--guardar-crudo", metavar="DIR", help="guarda lo descargado en DIR")
    ap.add_argument("--usar-crudo", metavar="DIR", help="no descarga: lee <slug>.geojson desde DIR")
    ap.add_argument("--solo", action="append", help="slug de comuna (repetible)")
    ap.add_argument("--sin-resumen", action="store_true", help="no imprime los valores distintos")
    a = ap.parse_args(argv)

    os.makedirs(a.salida, exist_ok=True)
    capas = [c for c in CAPAS if not a.solo or c["slug"] in a.solo]
    ruta_indice = os.path.join(a.salida, "indice.json")
    indice_total = []
    if a.solo and os.path.exists(ruta_indice):  # conserva las comunas que no se rehacen
        with open(ruta_indice, encoding="utf-8") as fh:
            rehechas = {c["comuna"] for c in capas}
            indice_total = [e for e in json.load(fh) if e["comuna"] not in rehechas]

    for capa in capas:
        if a.usar_crudo:
            with open(os.path.join(a.usar_crudo, capa["slug"] + ".geojson"), encoding="utf-8") as fh:
                fc = json.load(fh)
            print("%s: %d registros leídos de %s" % (capa["slug"], len(fc["features"]), a.usar_crudo))
        else:
            print("%s: descargando %s …" % (capa["slug"], capa["servicio"]), flush=True)
            fc, meta = descargar_capa(capa)
            print("%s: %d registros" % (capa["slug"], len(fc["features"])))
            if a.guardar_crudo:
                os.makedirs(a.guardar_crudo, exist_ok=True)
                for sufijo, obj in ((".geojson", fc), (".meta.json", meta)):
                    with open(os.path.join(a.guardar_crudo, capa["slug"] + sufijo), "w", encoding="utf-8") as fh:
                        json.dump(obj, fh, ensure_ascii=False)
        if not a.sin_resumen:
            resumen_campos(capa["slug"], fc)

        variantes, indice = agrupar(capa, fc)
        tol = 0.0
        datos = serializar(a_geojson(variantes, tol))
        while len(datos) > LIMITE_BYTES:
            tol = 0.5 if tol == 0 else round(tol * 1.5, 2)
            if tol > 20:
                print("AVISO: %s sigue sobre 3 MB con tolerancia 20 m; se deja así." % capa["slug"])
                break
            datos = serializar(a_geojson(variantes, tol))
        if tol > 0:
            nota = ("Geometría simplificada (Douglas-Peucker, tolerancia %s m) para que el archivo quede "
                    "bajo ~3 MB: sirve para ubicar la zona, no para deslindes." % fmt(tol))
            for v in variantes:
                v["props"]["observaciones"].append(nota)
            for e in indice:
                e["observaciones"].append(nota)
            print("%s: geometría simplificada con tolerancia %s m" % (capa["slug"], fmt(tol)))
        descartes = collections.Counter()
        datos = serializar(a_geojson(variantes, tol, descartes))
        if descartes:
            print("%s: descartadas %d astillas (anillos exteriores) y %d huecos que colapsan al redondear a ~0,1 m"
                  % (capa["slug"], descartes["exteriores"], descartes["huecos"]))

        ruta = os.path.join(a.salida, capa["slug"] + ".geojson")
        with open(ruta, "wb") as fh:
            fh.write(datos)
        print("%s: escrito %s (%d bytes, %d features)" % (capa["slug"], ruta, len(datos), len(variantes)))
        resumen_normalizado(capa["slug"], variantes, indice, len(fc["features"]))
        indice_total.extend(indice)

    orden = {c["comuna"]: i for i, c in enumerate(CAPAS)}
    indice_total.sort(key=lambda e: (orden.get(e["comuna"], 99), str(e["zona"])))
    with open(ruta_indice, "w", encoding="utf-8") as fh:
        json.dump(indice_total, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print("\nescrito %s (%d zonas)" % (ruta_indice, len(indice_total)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
