"""Respuestas de ejemplo de la API (`/api/cad`) con datos reales, y un LEEME.md que explica cada endpoint.

`nextbrick-cad ejemplos --salida cad/ejemplos` escribe un JSON por endpoint (el cuerpo de la respuesta,
tal cual lo devuelve la API) y `LEEME.md`. Sirven para construir la web sin levantar el motor y como
documentación viva: se regeneran con el mismo comando cuando cambian los datos o el motor.

Si FastAPI está instalado, las respuestas se piden de verdad a la API (con `TestClient`); si no, se
arman con las mismas funciones de `servicios` que usa la API.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import servicios as S
from .datos import Datos

BASE = "/api/cad"

# Cada endpoint: archivo, método, ruta, cuerpo o parámetros, para qué sirve y qué trae la respuesta.
CAMPOS_VERIFICAR = [
    ("veredicto", "cabe · cabe_con_complementos · cabe_sujeto_a_confirmacion · faltan_datos · no_cabe"),
    ("chequeos[]", "un chequeo por norma: `id`, `titulo`, `frase` (en palabras), `estado` (cumple, no_cumple, "
                   "requiere_complemento, sin_dato, por_confirmar), `valor` y `limite` (con `unidad`), `fuente` "
                   "{texto, url} y `geometria_falla` (GeoJSON en metros del lote, si falla)"),
    ("emplazamiento", "dónde quedó la vivienda: `huella` (polígono), `origen` [x, y] y `rotacion_grados` (para "
                      "volver a pedir la misma posición), `retiros_m` por lado, `adosamientos` y `area_edificable`"),
    ("fichas[]", "complementos que el lote le agrega a la VIT (térmico, fundación, sanitario…), con alternativas, "
                 "partidas y costo en UF"),
    ("costo_complementos_uf / _clp", "suma de la alternativa más barata de cada ficha (null si falta algún precio)"),
    ("precios_ficticios / etiqueta_precios", "true y «precios de ejemplo (ficticios)» mientras se usen los precios "
                                             "de ejemplo: la web debe mostrar esa etiqueta junto a cada costo"),
    ("cantidades_estimadas", "qué cantidades se estimaron con un supuesto (ver `supuesto` en cada partida)"),
    ("fuente_precios", "de dónde salieron los precios: `origen` (`archivo`, `url` o `estudio`), `ruta` y "
                       "`codigos_de_respaldo` (códigos que el estudio no trae, tomados del archivo de ejemplo)"),
    ("observaciones", "notas del motor en palabras (qué se supuso, qué falta)"),
    ("svg / svg_isometrico", "la planta con cortes y chequeos, y la vista 3D, como texto SVG listo para insertar "
                             "(escalan con el contenedor; colores de texto por `currentColor`)"),
    ("lote_poligono, lote_frente_arista, ancho_calle_m", "geometría del lote para dibujarlo en la web"),
]

ENDPOINTS: list[dict[str, Any]] = [
    {"archivo": "vit.json", "metodo": "GET", "ruta": "/vit", "titulo": "VIT disponibles",
     "para_que": "Lista las viviendas industrializadas tipo (VIT) que el motor conoce.",
     "campos": [("id", "identificador para los otros endpoints"), ("nombre, fabricante", "cómo se llama y quién la hace"),
                ("pisos, altura_total_m, unidades", "pisos, alto total (m) y viviendas que tiene"),
                ("huella_m", "[ancho, fondo] de la huella en metros"),
                ("sup_edificada_total_m2", "superficie construida total"), ("ficticio", "true si es un dato de prueba")]},
    {"archivo": "lotes.json", "metodo": "GET", "ruta": "/lotes", "titulo": "Lotes disponibles",
     "para_que": "Lista los lotes de ejemplo (dibujados dentro de zonas reales de planes reguladores).",
     "campos": [("id", "identificador"), ("nombre, comuna, region_codigo, zona", "dónde está y en qué zona del plan regulador"),
                ("centro", "[lon, lat] aproximado"), ("ancho_calle_m", "ancho de la calle del frente"),
                ("ficticio", "true si el lote (o parte de sus datos) es inventado"), ("historia", "para qué sirve este lote en la demo")]},
    {"archivo": "lote.json", "metodo": "GET", "ruta": "/lotes/{id}", "titulo": "Un lote con su zona",
     "para_que": "El lote completo y las normas de la zona del plan regulador donde cae.",
     "campos": [("lote", "polígono (metros), frente, calle, suelo, servicios sanitarios, altitud…"),
                ("zona", "normas de la zona: antejardín, distanciamiento, COS, CC, altura, densidad, subdivisión mínima, "
                         "con su fuente"), ("historia", "la historia del lote en la demo")]},
    {"archivo": "verificar-general.json", "metodo": "POST", "ruta": "/verificar", "titulo": "Verificar (norma general)",
     "para_que": "¿Cabe esta VIT en este lote con el plan regulador y la OGUC? Devuelve el veredicto, cada "
                 "chequeo en palabras y los planos. Con `emplazamiento` se prueba una posición dada (cualquier "
                 "ángulo); sin él, el motor busca la mejor.",
     "cuerpo_doc": [("vit, lote", "ids (obligatorios)"),
                    ("regimen", "«general» (plan regulador + OGUC), «art_6_2_9» (densificación predial) o «ambos»"),
                    ("emplazamiento", "opcional: {x, y, rotacion_grados} — dónde va el (0,0) de la huella y cuánto gira"),
                    ("modo_distanciamiento", "«por_fachada» (mira qué fachadas tienen ventanas) o «conservador»"),
                    ("incluir_verdes", "agrega alternativas más verdes opcionales"),
                    ("svg / isometrico", "incluir la planta (y la vista 3D) en la respuesta; por omisión, sí")],
     "campos": CAMPOS_VERIFICAR},
    {"archivo": "verificar-art_6_2_9.json", "metodo": "POST", "ruta": "/verificar", "titulo": "Verificar (art. 6.2.9)",
     "para_que": "Lo mismo con el régimen de densificación predial (art. 6.2.9 de la OGUC): antejardín y "
                 "distanciamientos menores, adosamiento, tope de pisos, y condiciones propias del artículo.",
     "campos": CAMPOS_VERIFICAR + [
         ("condiciones_regimen[]", "condiciones del art. 6.2.9 (uso, tamaño del predio, viviendas, patio, "
                                   "beneficiarios, financiamiento…), cada una con estado"),
         ("no_aplican[]", "normas del plan regulador que este régimen deja fuera, con el motivo")]},
    {"archivo": "verificar-ambos.json", "metodo": "POST", "ruta": "/verificar", "titulo": "Verificar con los dos regímenes",
     "para_que": "Los dos regímenes lado a lado y una frase que los compara.",
     "campos": [("veredictos", "{general, art_6_2_9}"), ("comparacion", "frase en palabras: qué cambia entre uno y otro"),
                ("general, art_6_2_9", "cada uno con la misma forma que la respuesta de un régimen (incluye svg)")]},
    {"archivo": "emplazar-sugerir.json", "metodo": "POST", "ruta": "/emplazar/sugerir", "titulo": "Sugerir dónde ponerla",
     "para_que": "Hasta `n` posiciones distintas donde la VIT cabe, ya verificadas y ordenadas (mejor veredicto, "
                 "menos cosas por confirmar, la posición más simple primero).",
     "cuerpo_doc": [("vit, lote", "ids"), ("regimen", "«general», «art_6_2_9» o «ambos» (una lista por régimen)"),
                    ("n", "cuántas posiciones, de 1 a 20 (por omisión 5)")],
     "campos": [("sugerencias[]", "cada una con `rango`, `emplazamiento` {x, y, rotacion_grados} (mándelo a /verificar "
                                  "para ver el plano), `descripcion` en palabras, `veredicto`, `por_confirmar`, "
                                  "`patio_m2`, `retiros_m`, `adosada` y `huella`"),
                ("veredicto_automatico", "lo que da /verificar sin emplazamiento"),
                ("revisadas", "cuántas posiciones se probaron"),
                ("nota", "si no cabe en ninguna: por qué")]},
    {"archivo": "comparar.json", "metodo": "POST", "ruta": "/comparar", "titulo": "La misma VIT en varios lotes",
     "para_que": "¿En cuál de estos lotes me conviene poner esta VIT? Semáforo, puntaje y costo por lote.",
     "cuerpo_doc": [("vit", "id"), ("lotes", "ids (opcional: por omisión, todos)"),
                    ("regimen", "«general», «art_6_2_9» o «ambos» (elige el mejor régimen por lote)"),
                    ("pesos", "opcional: pesos del mandante para el puntaje")],
     "campos": [("filas[]", "un lote por fila, del mejor al peor: `semaforo`, `veredicto`, `puntaje` (0 a 100) y "
                            "`detalle_puntaje`, `no_cumple`, `por_confirmar`, `sin_dato`, `fichas` con su costo, "
                            "`retiros_m`; con «ambos», además `mejor_regimen`, `veredictos` y `comparacion`"),
                ("formula, pesos", "cómo se calcula el puntaje y con qué pesos del mandante"),
                ("notas, pilares_sin_indicador", "advertencias del puntaje en palabras")]},
    {"archivo": "zonas-buscar.json", "metodo": "GET", "ruta": "/zonas/buscar", "titulo": "¿En qué zonas cabe?",
     "para_que": "Búsqueda al revés: para un lote rectangular supuesto, en qué zonas de los planes reguladores "
                 "cargados cabe la VIT.",
     "params_doc": [("vit", "id"), ("superficie_m2", "m² del lote supuesto (proporción 1:2), o bien frente_m y fondo_m"),
                    ("regimen", "«general» o «art_6_2_9»"), ("comuna", "opcional: solo esa comuna"),
                    ("incluir_no_cabe", "incluir también las zonas donde no cabe")],
     "campos": [("lote_supuesto", "frente, fondo y superficie que se supusieron"),
                ("resultados[]", "una zona por fila: `comuna`, `zona`, `semaforo`, `veredicto` y por qué"),
                ("zonas_revisadas", "cuántas zonas se revisaron")]},
]

OTROS = [
    ("GET", "/svg?vit=&lote=&regimen=&vista=planta|isometrica", "el SVG solo (image/svg+xml), para usar en un <img>"),
    ("GET", "/dxf?vit=&lote=&regimen=", "descarga el DXF por capas para abrir en AutoCAD, BricsCAD o LibreCAD"),
    ("GET", "/casos", "los casos reales calculados a mano contra el motor (OK / DIFIERE)"),
    ("GET", "/demo", "galería HTML de todas las VIT × lotes; pide los planos a esta misma API"),
]


def elegir_par(datos: Datos) -> tuple[str, str]:
    """Una VIT y un lote que ilustren bien: el primero donde los dos regímenes dan veredictos distintos."""
    from .motor import evaluar

    vits, lotes = sorted(datos.vits()), sorted(datos.lotes())
    for v in vits:
        for lo in lotes:
            ev = evaluar(datos, v, lo, regimen="ambos")
            if ev.general.veredicto != ev.art_6_2_9.veredicto:
                return v, lo
    return vits[0], lotes[0]


def pedidos(vit: str, lote: str) -> list[dict[str, Any]]:
    """(archivo, método, ruta con parámetros, cuerpo) de cada ejemplo."""
    return [
        {"archivo": "vit.json", "metodo": "GET", "ruta": "/vit"},
        {"archivo": "lotes.json", "metodo": "GET", "ruta": "/lotes"},
        {"archivo": "lote.json", "metodo": "GET", "ruta": f"/lotes/{lote}"},
        {"archivo": "verificar-general.json", "metodo": "POST", "ruta": "/verificar",
         "cuerpo": {"vit": vit, "lote": lote, "regimen": "general"}},
        {"archivo": "verificar-art_6_2_9.json", "metodo": "POST", "ruta": "/verificar",
         "cuerpo": {"vit": vit, "lote": lote, "regimen": "art_6_2_9"}},
        {"archivo": "verificar-ambos.json", "metodo": "POST", "ruta": "/verificar",
         "cuerpo": {"vit": vit, "lote": lote, "regimen": "ambos"}},
        {"archivo": "emplazar-sugerir.json", "metodo": "POST", "ruta": "/emplazar/sugerir",
         "cuerpo": {"vit": vit, "lote": lote, "regimen": "ambos", "n": 3}},
        {"archivo": "comparar.json", "metodo": "POST", "ruta": "/comparar", "cuerpo": {"vit": vit, "regimen": "ambos"}},
        {"archivo": "zonas-buscar.json", "metodo": "GET", "ruta": f"/zonas/buscar?vit={vit}&superficie_m2=500&regimen=general"},
    ]


def _con_servicios(datos: Datos, p: dict[str, Any]) -> Any:
    from urllib.parse import parse_qs, urlparse

    ruta = urlparse(p["ruta"])
    q = {k: v[0] for k, v in parse_qs(ruta.query).items()}
    c = p.get("cuerpo") or {}
    if ruta.path == "/vit":
        return S.listar_vit(datos)
    if ruta.path == "/lotes":
        return S.listar_lotes(datos)
    if ruta.path.startswith("/lotes/"):
        return S.buscar_lote(datos, ruta.path.removeprefix("/lotes/"))
    if ruta.path == "/verificar":
        ev = S.evaluar_ids(datos, c["vit"], c["lote"], regimen=c.get("regimen", "general"))
        return S.resultado(ev, con_svg=True)
    if ruta.path == "/emplazar/sugerir":
        return S.sugerir_emplazamientos(datos, c["vit"], c["lote"], regimen=c.get("regimen", "general"), n=c.get("n", 5))
    if ruta.path == "/comparar":
        return S.comparar_lotes(datos, c["vit"], c.get("lotes"), regimen=c.get("regimen", "general"))
    if ruta.path == "/zonas/buscar":
        return S.buscar_zonas(datos, q["vit"], regimen=q.get("regimen", "general"),
                              superficie_m2=float(q["superficie_m2"]))
    raise ValueError(p["ruta"])


def _cliente(datos: Datos):
    try:
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
    except ImportError:
        return None
    import os

    from .api import router

    os.environ["NEXTBRICK_CAD_DATA"] = str(datos.raiz)
    app = FastAPI()
    app.include_router(router, prefix=BASE)
    return TestClient(app)


def generar_ejemplos(datos: Datos, salida: str | Path, *, vit: str | None = None, lote: str | None = None) -> list[Path]:
    """Escribe un JSON por endpoint y LEEME.md en `salida`. Devuelve las rutas escritas."""
    import os

    salida = Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    if vit is None or lote is None:
        v0, l0 = elegir_par(datos)
        vit, lote = vit or v0, lote or l0
    datos.vit(vit), datos.lote(lote)  # KeyError si no existen
    previo = os.environ.get("NEXTBRICK_CAD_DATA")
    cliente = _cliente(datos)
    escritos: list[Path] = []
    try:
        for p in pedidos(vit, lote):
            if cliente is not None:
                r = (cliente.get(BASE + p["ruta"]) if p["metodo"] == "GET"
                     else cliente.post(BASE + p["ruta"], json=p["cuerpo"]))
                if r.status_code != 200:
                    raise RuntimeError(f"{p['metodo']} {p['ruta']}: {r.status_code} {r.text[:300]}")
                cuerpo = r.json()
            else:
                cuerpo = S.a_json(_con_servicios(datos, p))
            ruta = salida / p["archivo"]
            ruta.write_text(json.dumps(cuerpo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            escritos.append(ruta)
    finally:
        if cliente is not None:
            if previo is None:
                os.environ.pop("NEXTBRICK_CAD_DATA", None)
            else:
                os.environ["NEXTBRICK_CAD_DATA"] = previo
    leeme = salida / "LEEME.md"
    leeme.write_text(leeme_md(vit, lote, datos), encoding="utf-8")
    escritos.append(leeme)
    return escritos


def _tabla(filas: list[tuple[str, str]], cab: tuple[str, str] = ("campo", "qué es")) -> list[str]:
    out = [f"| {cab[0]} | {cab[1]} |", "|---|---|"]
    out += [f"| `{a}` | {b} |" for a, b in filas]
    return out


def leeme_md(vit: str, lote: str, datos: Datos) -> str:
    """LEEME.md: cada endpoint en palabras simples, con el pedido exacto del ejemplo."""
    pp = {p["archivo"]: p for p in pedidos(vit, lote)}
    precios = "ficticios (de ejemplo)" if datos.resumen().get("precios_ficticios") else "del traspaso real"
    L = [
        "# Ejemplos de la API del motor CAD (`/api/cad`)",
        "",
        "Respuestas reales del motor con los datos de `cad/data`, para construir la web sin levantar el "
        "motor. Se regeneran con:",
        "",
        "```bash",
        "cd cad && uv run nextbrick-cad ejemplos --salida ejemplos",
        "```",
        "",
        f"Los ejemplos usan la VIT `{vit}` y el lote `{lote}` (el primer par donde la norma general y el "
        f"art. 6.2.9 dan veredictos distintos). Los precios de los complementos son {precios}: mientras lo "
        "sean, cada costo viene con `precios_ficticios: true` y la web debe mostrar la etiqueta "
        "«precios de ejemplo (ficticios)».",
        "",
        "Todas las rutas van bajo `/api/cad`. Errores: id desconocido → 404; pedido inválido → 422 (con "
        "`detail` en palabras); datos mal formados → 500.",
        "",
        "## Palabras que conviene saber",
        "",
        "- **VIT**: vivienda industrializada tipo, aprobada por el Minvu; se repite sin volver a aprobarla.",
        "- **Régimen**: con qué reglas se revisa. «general» = plan regulador de la comuna + OGUC; "
        "«art_6_2_9» = densificación predial (OGUC art. 6.2.9), con reglas propias.",
        "- **Veredicto**: `cabe`, `cabe_con_complementos` (cabe si se agrega, p. ej., aislación), "
        "`cabe_sujeto_a_confirmacion` (cabe, pero algo lo tiene que confirmar la Dirección de Obras), "
        "`faltan_datos` o `no_cabe`.",
        "- **Emplazamiento**: dónde queda la vivienda en el lote: `x`, `y` (metros, del (0,0) de la huella) y "
        "`rotacion_grados` (giro antihorario; cualquier ángulo).",
        "",
    ]
    for e in ENDPOINTS:
        p = pp[e["archivo"]]
        L += [f"## {e['titulo']} — `{e['metodo']} /api/cad{e['ruta']}`", "", e["para_que"], "",
              f"Ejemplo: [`{e['archivo']}`]({e['archivo']})", ""]
        if p.get("cuerpo") is not None:
            L += ["Pedido:", "", "```http", f"{p['metodo']} /api/cad{p['ruta']}", "Content-Type: application/json", "",
                  json.dumps(p["cuerpo"], ensure_ascii=False), "```", ""]
        else:
            L += ["Pedido:", "", "```http", f"{p['metodo']} /api/cad{p['ruta']}", "```", ""]
        if e.get("cuerpo_doc"):
            L += ["Cuerpo:", ""] + _tabla(e["cuerpo_doc"]) + [""]
        if e.get("params_doc"):
            L += ["Parámetros:", ""] + _tabla(e["params_doc"], ("parámetro", "qué es")) + [""]
        L += ["Respuesta:", ""] + _tabla(e["campos"]) + [""]
    L += ["## Otros endpoints", "", "| método | ruta | qué hace |", "|---|---|---|"]
    L += [f"| {m} | `/api/cad{r}` | {d} |" for m, r, d in OTROS]
    L += ["", "Para probar desde la terminal (con la API corriendo):", "", "```bash",
          "curl -s -X POST localhost:8000/api/cad/verificar -H 'Content-Type: application/json' \\",
          f"  -d '{{\"vit\": \"{vit}\", \"lote\": \"{lote}\", \"regimen\": \"ambos\", \"svg\": false}}'",
          "```", ""]
    return "\n".join(L)
