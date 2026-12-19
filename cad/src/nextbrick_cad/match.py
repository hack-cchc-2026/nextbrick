"""Página «¿En qué lote cabe esta casa?»: match vivienda ↔ lote, con el puente de AutoCAD.

Una sola página HTML autocontenida (sin CDN). A la izquierda la vivienda (VIT); al medio los lotes (los reales
primero) con un semáforo por régimen; a la derecha el lote elegido: veredicto con la norma general y con el
art. 6.2.9, lo que falla con su número, su límite y su fuente, complementos y costos, la planta y una vista 3D
con el entorno de OpenStreetMap, el DXF, controles para mover la casa y el puente de AutoCAD.

- `modo="estatico"` (`nextbrick-cad match`, se abre con doble clic): trae dentro el resultado del motor de cada
  VIT × lote × régimen, con la casa donde la ubica el motor. Mover la casa necesita la API (lo dice la página).
- `modo="api"` (`GET /api/cad/match`): los mismos datos para abrir al tiro, y cada movimiento, «mejor posición»,
  licitación (`?licitacion=&preset=`) y DXF se piden a la API en `base_api`.

Enlaces directos: `?vit=&lote=&regimen=` (general | art_6_2_9), `?licitacion=&preset=` (pasan a la API) y
`?puente=http://127.0.0.1:PUERTO` (otro puerto del puente, solo localhost).
"""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

from shapely.geometry import box, mapping
from shapely.geometry.base import BaseGeometry

from .datos import Datos
from .motor import evaluar
from .servicios import nombre_archivo
from .verificar import es_conjunto, origen_lote

ACTIVOS = Path(__file__).with_name("activos_match")
VIT_DESTACADA = "baumax-pequeno-condominio-3p"
PUENTE = "http://127.0.0.1:8765"  # el puente local de AutoCAD (cad/autocad); la página lo deja en una constante
REGIMENES = ("general", "art_6_2_9")
MARGEN_CONTEXTO_M = 45.0
VEREDICTO_TXT = {
    "cabe": "Cabe", "cabe_con_complementos": "Cabe con complementos",
    "cabe_sujeto_a_confirmacion": "Cabe, sujeto a confirmar", "faltan_datos": "Faltan datos", "no_cabe": "No cabe",
}
SEMAFORO = {"cabe": "verde", "cabe_con_complementos": "amarillo", "cabe_sujeto_a_confirmacion": "azul",
            "faltan_datos": "gris", "no_cabe": "rojo"}
ESTADO_TXT = {"cumple": "cumple", "no_cumple": "no cumple", "requiere_complemento": "requiere complemento",
              "sin_dato": "sin dato", "por_confirmar": "por confirmar"}


def _e(s: object) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def _json_script(obj: Any) -> str:
    s = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return s.replace("</", "<\\/").replace("<!--", "<\\!--")


def _r(x: Any, dec: int = 3) -> Any:
    """Redondea números (también dentro de listas) para que el JSON embebido pese menos."""
    if isinstance(x, float):
        return round(x, dec)
    if isinstance(x, (list, tuple)):
        return [_r(v, dec) for v in x]
    if isinstance(x, dict):
        return {k: _r(v, dec) for k, v in x.items()}
    return x


class _Tabla:
    """Textos repetidos (fuentes, observaciones, motivos) una sola vez; los resultados guardan su índice."""

    def __init__(self) -> None:
        self.items: list[Any] = []
        self._i: dict[str, int] = {}

    def __call__(self, x: Any) -> int | None:
        if x is None or x == "":
            return None
        k = json.dumps(x, ensure_ascii=False, sort_keys=True)
        if k not in self._i:
            self._i[k] = len(self.items)
            self.items.append(x)
        return self._i[k]


def _chequeos(lista: list[dict[str, Any]], F: _Tabla) -> list[list[Any]]:
    out = []
    for c in lista:
        f = c.get("fuente")
        out.append([c["id"], 1 if c.get("grupo") == "aprobacion_vit" else 0, c.get("titulo"), c.get("frase"),
                    c["estado"], _r(c.get("valor")), _r(c.get("limite")), c.get("unidad"),
                    F({"texto": f.get("texto"), "url": f.get("url")}) if f else None,
                    _r(c.get("geometria_falla"), 3) if c.get("geometria_falla") else None])
    return out


def compactar(r: dict[str, Any], F: _Tabla, T: _Tabla) -> dict[str, Any]:
    """Un régimen de `a_dict()` en la forma corta que lee la página (la misma que arma `desdeApi` en el JS)."""
    e = r.get("emplazamiento") or {}
    ae = e.get("area_edificable")
    fichas = []
    for f in r.get("fichas") or []:
        alts = [[a.get("titulo"), _r(a.get("costo_uf"), 2), bool(a.get("mas_verde")), a.get("aplica") == "falta_dato"]
                for a in f.get("alternativas") or []]
        fichas.append({"id": f.get("id"), "t": f.get("titulo"), "m": [T(x) for x in f.get("motivo") or []],
                       "a": alts, "min": _r(f.get("costo_minimo_uf"), 2)})
    fp = r.get("fuente_precios") or {}
    return {
        "v": r["veredicto"], "t": r.get("titular"),
        "ch": _chequeos(r.get("chequeos") or [], F),
        "cd": _chequeos(r.get("condiciones_regimen") or [], F),
        "na": [[x.get("titulo"), T(x.get("motivo"))] for x in r.get("no_aplican") or []],
        "ob": [T(x) for x in r.get("observaciones") or []],
        "nr": [T({"corto": x.get("corto"), "texto": x.get("texto")}) for x in r.get("no_revisado") or []],
        "e": {"o": _r(e.get("origen")), "r": _r(e.get("rotacion_grados"), 4), "h": _r(e.get("huella")),
              "ae": _r(mapping(ae) if isinstance(ae, BaseGeometry) else ae, 2) if ae else None,
              "rt": _r(e.get("retiros_m"), 2), "m": e.get("modo"), "fu": _r(e.get("fuera_del_lote_m2"), 2)},
        "fi": fichas, "cu": _r(r.get("costo_complementos_uf"), 2), "pf": r.get("precios_ficticios"),
        "ep": r.get("etiqueta_precios"), "fp": fp.get("origen") if isinstance(fp, dict) else None,
    }


def _contexto(datos: Datos, lote_id: str, poligono: list) -> dict[str, Any] | None:
    """El entorno de OSM recortado alrededor del lote, en metros del lote y con 0,1 m de precisión."""
    ctx = datos.contexto_de(lote_id)
    if ctx is None:
        return None
    xs, ys = [p[0] for p in poligono], [p[1] for p in poligono]
    caja = box(min(xs) - MARGEN_CONTEXTO_M, min(ys) - MARGEN_CONTEXTO_M,
               max(xs) + MARGEN_CONTEXTO_M, max(ys) + MARGEN_CONTEXTO_M)

    def geo(g: BaseGeometry) -> Any:
        g = g.intersection(caja).simplify(0.15)
        return None if g.is_empty else _r(mapping(g), 1)

    calles = [{"g": geo(c.geom), "n": c.nombre, "a": round(c.ancho_m, 1), "s": c.ancho_supuesto} for c in ctx.calles]
    edif = [{"g": geo(b.geom), "h": round(b.altura_m, 1), "s": b.altura_supuesta} for b in ctx.edificios]
    agua = [{"g": geo(a.geom)} for a in ctx.agua]
    verde = [{"g": geo(a.geom)} for a in ctx.verde]
    return {"calles": [x for x in calles if x["g"]], "edificios": [x for x in edif if x["g"]],
            "agua": [x for x in agua if x["g"]], "verde": [x for x in verde if x["g"]],
            "ilustrativa": ctx.ubicacion_ilustrativa, "etiqueta": ctx.etiqueta, "atribucion": ctx.atribucion,
            "norte": _r(list(ctx.norte()), 4) if hasattr(ctx, "norte") else None}


def _vit(v) -> dict[str, Any]:
    a = v.aprobacion
    fuentes = [{"texto": f.texto, "url": f.url} for f in (v.fuentes or [])]
    return {
        "id": v.id, "nombre": v.nombre, "fabricante": v.fabricante, "pisos": v.pisos, "altura": v.altura_total_m,
        "altura_piso": v.altura_piso_m, "unidades": v.unidades, "sup": v.sup_edificada_total_m2,
        "huella": _r([list(p) for p in v.huella]), "programa": v.programa, "codigo": v.codigo_aprobacion,
        "sistema": v.sistema_constructivo, "ficticio": v.ficticio, "nota_ficticio": v.nota_ficticio,
        "aprobacion": None if a is None else {"zonas_termicas": a.zonas_termicas, "zona_sismica": a.zona_sismica,
                                              "suelo": a.suelo_tipo, "pisos_max": a.pisos_max},
        "fuentes": fuentes,
    }


def _lote(datos: Datos, lid: str) -> dict[str, Any]:
    from shapely.geometry import Polygon

    lo = datos.lote(lid)
    cr = lo.crudo if isinstance(lo.crudo, dict) else {}
    ol = origen_lote(lo)
    caso = cr.get("caso_real") or None
    pol = [list(p) for p in lo.poligono]
    return {
        "id": lid, "nombre": lo.nombre, "comuna": lo.comuna, "region": lo.region_codigo, "zona": lo.zona,
        "area": round(Polygon(lo.poligono).area, 1), "poligono": _r(pol), "frente": lo.frente_arista,
        "frentes": list(lo.frentes_aristas), "ancho_calle": lo.ancho_calle_m, "ficticio": lo.ficticio,
        "origen": {k: ol.get(k) for k in ("tipo", "etiqueta", "fuente", "url", "escala", "nota_escala") if ol.get(k)},
        "nota": lo.nota_ficticio, "conjunto": es_conjunto(lo),
        "zonas_que_toca": cr.get("zonas_que_toca"),
        "caso": None if not caso else {k: caso.get(k) for k in ("tipo", "programa", "n_viviendas",
                                                                "anio_permiso_edificacion", "anio_recepcion_final",
                                                                "pisos", "nota", "fuente")},
        "observaciones": cr.get("observaciones") if es_conjunto(lo) else None,
        "suelo_ficticio": lo.suelo_ficticio, "sanitario_ficticio": lo.sanitario.ficticio,
        "contexto": _contexto(datos, lid, pol),
    }


def _orden_lotes(datos: Datos) -> list[str]:
    """Reales primero (polígonos Minvu y sitios de OSM), después los ficticios; dentro, por comuna e id."""
    def clave(lid: str) -> tuple:
        lo = datos.lote(lid)
        t = origen_lote(lo)["tipo"]
        return ({"real_minvu": 0, "real_osm": 1, "real": 1}.get(t, 2), lo.comuna or "", lid)
    return sorted(datos.lotes(), key=clave)


def _con_todos_sus_datos(r: dict[str, Any]) -> bool:
    """El mismo criterio de `servicios.vista_demo` sobre un régimen de `a_dict()`: veredicto definitivo y ningún
    chequeo por confirmar ni dato del plan regulador faltante (una prueba compara las dos listas)."""
    if r["veredicto"] not in ("cabe", "cabe_con_complementos", "no_cabe"):
        return False
    return not any(c["estado"] == "por_confirmar" or (c["estado"] == "sin_dato" and c.get("grupo") == "plan_regulador")
                   for c in (r.get("chequeos") or []) + (r.get("condiciones_regimen") or []))


def datos_match(datos: Datos) -> dict[str, Any]:
    """Todo lo que la página necesita sin conexión: VIT, lotes con su entorno y el resultado del motor de cada
    VIT × lote × régimen (con la casa donde la ubica el motor), en forma corta."""
    F, T = _Tabla(), _Tabla()
    vits = {vid: _vit(v) for vid, v in sorted(datos.vits().items())}
    orden = _orden_lotes(datos)
    lotes = {lid: _lote(datos, lid) for lid in orden}
    res: dict[str, Any] = {}
    demo: dict[str, list[str]] = {}
    for vid in vits:
        for lid in orden:
            ev = evaluar(datos, vid, lid, regimen="ambos")
            d = ev.a_dict()
            res[f"{vid}|{lid}"] = {"c": d.get("comparacion"),
                                   **{reg[0]: compactar(d[reg], F, T) for reg in REGIMENES}}
            if _con_todos_sus_datos(d["general"]):
                demo.setdefault(vid, []).append(lid)
    destacada = VIT_DESTACADA if VIT_DESTACADA in vits else next(iter(vits))
    return {
        "vits": vits, "orden_vits": [destacada] + [v for v in vits if v != destacada], "destacada": destacada,
        "lotes": lotes, "orden_lotes": orden, "res": res, "demo": demo, "F": F.items, "T": T.items,
        "veredicto_txt": VEREDICTO_TXT, "semaforo": SEMAFORO, "estado_txt": ESTADO_TXT,
        "puente": PUENTE,
    }


def generar_match(datos: Datos, salida: str | Path | None = None, *, modo: str = "estatico",
                  base_api: str = "") -> str:
    """HTML de la página de match. Con `salida`, escribe `salida/match.html` (y en «estatico» también los DXF
    en `salida/dxf/`, con los mismos nombres que la galería). `modo="api"` pide los movimientos a `base_api`."""
    if modo not in ("estatico", "api"):
        raise ValueError("modo debe ser «estatico» o «api»")
    D = datos_match(datos)
    D["modo"] = modo
    D["base_api"] = base_api.rstrip("/")
    D["galeria"] = f"{D['base_api']}/demo" if modo == "api" else "index.html"
    D["recorrido"] = f"{D['base_api']}/recorrido" if modo == "api" else "recorrido.html"
    css = (ACTIVOS / "match.css").read_text(encoding="utf-8")
    js = (ACTIVOS / "match.js").read_text(encoding="utf-8")
    pagina = PLANTILLA.replace("@@CSS@@", css).replace("@@DATOS@@", _json_script(D)).replace("@@JS@@", js)
    if salida is not None:
        carpeta = Path(salida)
        carpeta.mkdir(parents=True, exist_ok=True)
        (carpeta / "match.html").write_text(pagina, encoding="utf-8")
        if modo == "estatico":
            escribir_dxf(datos, carpeta / "dxf")
    return pagina


def escribir_dxf(datos: Datos, carpeta: Path) -> int:
    """Los DXF de cada VIT × lote × régimen (casa donde la ubica el motor), si no están: el botón DXF sin conexión."""
    from .servicios import dxf_ids

    carpeta.mkdir(parents=True, exist_ok=True)
    n = 0
    for vid in sorted(datos.vits()):
        for lid in sorted(datos.lotes()):
            for reg in REGIMENES:
                ruta = carpeta / nombre_archivo(vid, lid, reg, "dxf")
                if not ruta.exists():
                    ruta.write_bytes(dxf_ids(datos, vid, lid, regimen=reg))
                    n += 1
    return n


PLANTILLA = """<!DOCTYPE html>
<html lang="es-CL">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>¿En qué lote cabe esta casa? · NextBrick</title>
<link rel="icon" href="data:,">
<style>@@CSS@@</style>
</head>
<body>
<div class="app">
<header class="cabeza">
  <div class="marca"><span class="logo-txt">Next<span>Brick</span></span></div>
  <div class="cab-txt"><p class="kicker">Match casa ↔ lote</p><h1>¿En qué lote cabe esta casa?</h1></div>
  <p class="licitacion" id="licitacion" hidden></p>
  <nav class="enlaces"><a id="a-galeria" href="#">Galería</a><a id="a-recorrido" href="#">Recorrido</a><button type="button" id="reiniciar" title="Vuelve al principio: descarta lo que quedó pedido a AutoCAD, lo suelta y deja esta página como recién abierta. No borra el dibujo de AutoCAD.">Reiniciar demo</button></nav>
  <span class="puente apagado" id="puente" title="Puente local de AutoCAD">AutoCAD: buscando el puente…</span>
</header>
<main class="cols">
  <section class="col col-vit" aria-labelledby="t-vit">
    <h2 id="t-vit" class="col-t">La casa</h2>
    <div id="vit-lista" class="vit-lista" role="radiogroup" aria-label="Vivienda tipo"></div>
    <article id="vit-ficha" class="vit-ficha"></article>
  </section>
  <section class="col col-lotes" aria-labelledby="t-lotes">
    <h2 id="t-lotes" class="col-t">Los lotes <span id="n-lotes" class="suave"></span></h2>
    <div class="filtros">
      <input id="buscar" type="search" placeholder="Buscar comuna, zona o nombre" aria-label="Buscar lote">
      <div class="filtros-fila">
        <select id="f-comuna" aria-label="Comuna"><option value="">Todas las comunas</option></select>
        <label class="chk"><input type="checkbox" id="f-reales"> solo reales</label>
      </div>
      <p class="leyenda-luces"><span class="luz s-verde"></span>cabe <span class="luz s-amarillo"></span>con complementos
        <span class="luz s-azul"></span>por confirmar <span class="luz s-gris"></span>faltan datos <span class="luz s-rojo"></span>no cabe</p>
    </div>
    <ol id="lotes" class="lotes" aria-label="Lotes"></ol>
  </section>
  <section class="col col-det" aria-live="polite" aria-labelledby="t-det">
    <div id="det" class="det"><p class="vacio">Elija un lote.</p></div>
  </section>
</main>
<footer class="pie suave">El veredicto es una ayuda para decidir, no un permiso: la Dirección de Obras Municipales tiene la
  última palabra. Normas: geoide.minvu.cl y OGUC (cada frase trae su fuente). Entorno © colaboradores de OpenStreetMap (ODbL).</footer>
</div>
<script type="application/json" id="nb-match-datos">@@DATOS@@</script>
<script>@@JS@@</script>
</body>
</html>
"""
