"""Galería «VIT en el lote»: una página HTML autocontenida para probar el motor sin saber CAD.

Una matriz con cada VIT (columnas) en cada lote (filas) y un semáforo por régimen (norma general y
art. 6.2.9). Al hacer clic en una casilla se abre el detalle: la planta y la vista isométrica, cada
chequeo como frase con su fuente, las condiciones del art. 6.2.9, las fichas de complemento con sus
alternativas y costos, y la descarga del DXF. Los términos técnicos muestran su definición en palabras
simples (de `oguc.json` → `definiciones`) al pasar el mouse o al enfocarlos con el teclado.

Dos modos:

- `"estatico"`: todo va dentro del HTML (resultados en un JSON y los SVG en `<template>`), sin red.
  Con `salida`, escribe `salida/index.html` y los DXF en `salida/dxf/`.
- `"api"`: la página trae la matriz y pide el detalle al hacer clic (`POST {base_api}/verificar`);
  el DXF se descarga de `{base_api}/dxf`. Pensado para servirse en `GET /api/cad/demo`.

La salida es determinista: los mismos datos dan el mismo HTML, byte a byte.
"""

from __future__ import annotations

import html
import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .comparar import SEMAFORO
from .datos import Datos
from .formato import num_es

MODOS = ("estatico", "api")
REGIMENES = ("general", "art_6_2_9")
REGIMEN_TXT = {"general": "Norma general (plan regulador + OGUC)", "art_6_2_9": "Densificación predial (art. 6.2.9)"}
REGIMEN_CORTO = {"general": "General", "art_6_2_9": "Art. 6.2.9"}
VEREDICTO_TXT = {
    "cabe": "Cabe", "cabe_con_complementos": "Cabe con complementos",
    "cabe_sujeto_a_confirmacion": "Cabe, sujeto a confirmación", "faltan_datos": "Faltan datos", "no_cabe": "No cabe",
}
ICONO_SEMAFORO = {"verde": "✓", "amarillo": "+", "azul": "!", "gris": "?", "rojo": "✗", "error": "⚠"}
SIGNIFICADO_SEMAFORO = [
    ("verde", "Cabe", "cumple todo lo que se pudo revisar."),
    ("amarillo", "Cabe con complementos", "cabe, pero el lote le pide algo extra a la VIT (aislación, fundación, conexión sanitaria)."),
    ("azul", "Cabe, sujeto a confirmación", "cabe, pero hay condiciones que debe confirmar la Dirección de Obras Municipales."),
    ("gris", "Faltan datos", "el plan regulador no informa alguna norma: no se puede asegurar."),
    ("rojo", "No cabe", "falla al menos una norma; el detalle dice cuál y por cuánto."),
]
TITULO_CONDICION = {
    "uso_residencial": "Uso residencial", "superficie_min": "Tamaño del predio",
    "unidades_por_superficie": "Viviendas según el tamaño del predio", "patio_min": "Patio",
    "beneficiarios": "Beneficiarios", "financiamiento": "Financiamiento", "predio_elegible": "Predio elegible",
}

# Glosario: (clave en oguc.json → definiciones, nombre visible, formas que se reconocen en el texto, respaldo)
GLOSARIO: list[tuple[str, str, list[str], str]] = [
    ("antejardin", "Antejardín", ["antejardines", "antejardín", "antejardin"],
     "Franja entre la calle y la línea desde donde se puede construir."),
    ("rasante", "Rasante", ["rasantes", "rasante"],
     "Línea inclinada imaginaria que nace en el borde del terreno; el edificio no puede pasarla."),
    ("distanciamiento", "Distanciamiento", ["distanciamientos", "distanciamiento"],
     "Distancia mínima entre la casa y el deslinde con el vecino."),
    ("coeficiente_ocupacion_suelo", "Coeficiente de ocupación de suelo (COS)",
     ["coeficiente de ocupación de suelo", "coeficiente de ocupación del suelo", "ocupación de suelo",
      "ocupación del suelo", "COS"],
     "Qué parte del terreno puede cubrir la casa vista desde arriba (por ejemplo 0,4 = 40 %)."),
    ("coeficiente_constructibilidad", "Constructibilidad", ["coeficiente de constructibilidad", "constructibilidad"],
     "Cuántos metros cuadrados se pueden construir en total, sumando todos los pisos, por cada metro de terreno."),
    ("densidad_bruta", "Densidad bruta", ["densidad bruta"],
     "Habitantes por hectárea contando el terreno más la mitad de la calle de enfrente."),
    ("adosamiento", "Adosamiento", ["adosamientos", "adosamiento", "adosadas", "adosados", "adosada", "adosado"],
     "Construir pegado al deslinde con el vecino, con límites de largo y de altura."),
    ("zona_termica", "Zona térmica", ["zonas térmicas", "zona térmica"],
     "Cada comuna está en una zona térmica, de la A (templada) a la I (muy fría); según la zona, la vivienda "
     "necesita más o menos aislación en muros, techo y ventanas."),
]
NUESTRA = " (definición nuestra)"


# --------------------------------------------------------------------------- utilidades


def _e(s: object) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def _json_script(obj: Any) -> str:
    """JSON seguro dentro de <script>: ordenado (determinista) y sin cerrar la etiqueta por accidente."""
    s = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return s.replace("</", "<\\/").replace("<!--", "<\\!--")


def glosario(datos: Datos) -> list[dict[str, Any]]:
    """Términos con su definición en palabras simples (oguc.json) o, si falta, una nuestra (marcada)."""
    defs = datos.normativa().definiciones or {}
    out = []
    for clave, nombre, formas, respaldo in GLOSARIO:
        d = defs.get(clave)
        texto = d if isinstance(d, str) else (d.get("texto") if isinstance(d, dict) else None)
        out.append({"clave": clave, "nombre": nombre, "formas": formas,
                    "definicion": texto if texto else respaldo + NUESTRA, "nuestra": not texto})
    return out


def _regex_glosario(glos: list[dict[str, Any]]) -> re.Pattern[str]:
    formas = sorted({f for g in glos for f in g["formas"]}, key=lambda s: (-len(s), s))
    return re.compile(r"(?<![^\W\d_])(" + "|".join(re.escape(f) for f in formas) + r")(?![^\W\d_])", re.IGNORECASE)


def glosar(texto: str, glos: list[dict[str, Any]]) -> str:
    """Texto plano → HTML escapado, con cada término técnico envuelto en un <span> con su definición."""
    por_forma = {f.lower(): g for g in glos for f in g["formas"]}
    rx = _regex_glosario(glos)

    def rep(m: re.Match[str]) -> str:
        g = por_forma[m.group(1).lower()]
        return (f'<span class="nb-termino" tabindex="0" data-def="{_e(g["definicion"])}" '
                f'aria-describedby="glos-{g["clave"]}">{m.group(1)}</span>')

    return rx.sub(rep, _e(texto))


def _semaforo(veredicto: str | None) -> str:
    return SEMAFORO.get(veredicto or "", "error")


def _pill(veredicto: str | None, texto: str | None = None) -> str:
    s = _semaforo(veredicto)
    txt = texto or VEREDICTO_TXT.get(veredicto or "", "Error")
    return f'<span class="sem sem-{s}"><span aria-hidden="true">{ICONO_SEMAFORO[s]}</span> {_e(txt)}</span>'


FICHA_CORTA = {"termico": "térmico", "fundacion": "fundación", "sanitario": "sanitario"}


def marca_tambien(r: dict[str, Any]) -> str:
    """Marca chica de la casilla con lo que el veredicto no dice: complementos y datos que faltan
    (bajo el art. 6.2.9 el «por confirmar» los tapa). Vacía si no hay nada que agregar."""
    t = r.get("tambien") or {}
    partes = []
    comp = [FICHA_CORTA.get(x, x) for x in t.get("complementos") or []]
    if comp and r.get("veredicto") != "cabe_con_complementos":
        partes.append("+ " + ", ".join(comp))
    faltan = t.get("faltan_datos") or []
    if faltan and r.get("veredicto") != "faltan_datos":
        partes.append(f"faltan {len(faltan)} dato{'s' if len(faltan) > 1 else ''}")
    return " · ".join(partes)


def _corto(titulo: str) -> str:
    return titulo.split(" (")[0].split(":")[0].lower()


def motivo(r: dict[str, Any]) -> str:
    """Razón corta del veredicto, para la casilla de la matriz."""
    conds = [{**c, "titulo": TITULO_CONDICION.get(c["id"], c["id"])} for c in r.get("condiciones_regimen") or []]
    todos = list(r.get("chequeos") or []) + conds
    for estado, pre in (("no_cumple", "no cumple"), ("requiere_complemento", "complementos"),
                        ("por_confirmar", "por confirmar"), ("sin_dato", "sin dato")):
        tits = [_corto(c["titulo"]) for c in todos if c["estado"] == estado
                and (estado != "sin_dato" or c.get("grupo") == "plan_regulador")]
        tits = list(dict.fromkeys(tits))
        if tits:
            extra = f" y {len(tits) - 2} más" if len(tits) > 2 else ""
            return f"{pre}: {', '.join(tits[:2])}{extra}"
    return "cumple todo lo revisado"


# --------------------------------------------------------------------------- resultados recortados (modo estático)

_CH = ("id", "grupo", "titulo", "frase", "estado", "fuente")
_COND = ("id", "texto", "frase", "estado", "fuente", "verificable")
_ALT = ("id", "titulo", "aplica", "opcional", "mas_verde", "notas_aplica", "costo_uf", "costo_clp", "nota_costo",
        "que_cambia", "fuente")
_ITEM = ("id", "texto", "aplica", "notas_aplica", "costo_uf", "nota_costo")


def _sub(d: dict[str, Any] | None, claves: tuple[str, ...]) -> dict[str, Any]:
    d = d or {}
    return {k: d.get(k) for k in claves if k in d}


def _ficha(f: dict[str, Any]) -> dict[str, Any]:
    out = _sub(f, ("id", "titulo", "gatillo", "motivo", "se_gatilla_si", "costo_minimo_uf", "combinacion_mas_barata",
                   "nota_costo", "nota_alternativas", "fuente_gatillo"))
    out["alternativas"] = [{**_sub(a, _ALT), "gana": _sub(a.get("gana"), ("texto", "eje"))} for a in f.get("alternativas") or []]
    out["lo_que_agrega_el_lote"] = {"items": [_sub(i, _ITEM) for i in (f.get("lo_que_agrega_el_lote") or {}).get("items") or []]}
    out["advertencias"] = [_sub(a, ("texto", "fuente")) for a in f.get("advertencias") or []]
    out["descartadas"] = [_sub(a, ("id", "titulo", "motivo")) for a in f.get("descartadas") or []]
    return out


def recortar(r: dict[str, Any]) -> dict[str, Any]:
    """El resultado del motor con solo lo que muestra el detalle (mismos nombres de campo que la API)."""
    out = _sub(r, ("vit", "lote", "regimen", "zona", "comuna", "veredicto", "titular", "tambien", "no_revisado",
                   "avisos_vit", "origen_lote",
                   "observaciones", "costo_complementos_uf", "costo_complementos_clp", "nota_costo", "no_aplican",
                   "precios_ficticios"))
    out["chequeos"] = [_sub(c, _CH) for c in r.get("chequeos") or []]
    if "condiciones_regimen" in r:
        out["condiciones_regimen"] = [_sub(c, _COND) for c in r["condiciones_regimen"]]
    out["emplazamiento"] = _sub(r.get("emplazamiento"), ("modo", "rotacion_grados", "retiros_m", "cabe_en_area_edificable"))
    out["fichas"] = [_ficha(f) for f in r.get("fichas") or []]
    return out


# --------------------------------------------------------------------------- evaluación de la matriz


def _cargar_iso() -> Callable[[Any], str] | None:
    try:
        from .isometrico import dibujar_isometrico
    except ImportError:
        return None
    return dibujar_isometrico


def _nombre_dxf(vit: str, lote: str, reg: str) -> str:
    return f"{vit}__{lote}__{reg}.dxf"


def _celdas(datos: Datos, completo: bool) -> tuple[dict[str, Any], dict[str, dict[str, str]], dict[str, bytes]]:
    """Evalúa cada VIT × lote con los dos regímenes. Devuelve (celdas, svgs por clave, dxf por archivo)."""
    from . import servicios as S
    from .motor import evaluar

    dibujar_svg = dxf_bytes = iso = None
    if completo:
        from .dxf import dxf_bytes
        from .svg import dibujar_svg

        iso = _cargar_iso()
    celdas: dict[str, Any] = {}
    svgs: dict[str, dict[str, str]] = {}
    dxfs: dict[str, bytes] = {}
    for vid in sorted(datos.vits()):
        for lid in sorted(datos.lotes()):
            clave = f"{vid}__{lid}"
            try:
                ev = evaluar(datos, vid, lid, regimen="ambos")
            except Exception as e:  # una casilla con error no tumba la galería: se muestra el error
                celdas[clave] = {"vit": vid, "lote": lid, "error": f"{type(e).__name__}: {e}"}
                continue
            res = {reg: S.resultado(getattr(ev, reg)) for reg in REGIMENES}
            c: dict[str, Any] = {
                "vit": vid, "lote": lid, "veredictos": ev.veredictos,
                "motivos": {reg: motivo(res[reg]) for reg in REGIMENES},
                "tambien": {reg: marca_tambien(res[reg]) for reg in REGIMENES},
            }
            if completo:
                c["comparacion"] = ev.comparacion
                c["dxf"] = {}
                svgs[clave] = {}
                for reg in REGIMENES:
                    e_reg = getattr(ev, reg)
                    c[reg] = recortar(res[reg])
                    svgs[clave][f"{reg}__planta"] = dibujar_svg(e_reg)
                    if iso is not None:
                        try:
                            svgs[clave][f"{reg}__iso"] = iso(e_reg)
                        except Exception as e:  # la vista 3D es un extra: si falla, se dice y sigue la planta
                            c.setdefault("iso_error", {})[reg] = f"{type(e).__name__}: {e}"
                    nombre = _nombre_dxf(vid, lid, reg)
                    try:
                        otro_reg = next((getattr(ev, r) for r in REGIMENES if r != reg), None)
                        dxfs[nombre] = dxf_bytes(e_reg, otro=otro_reg)
                        c["dxf"][reg] = f"dxf/{nombre}"
                    except Exception as e:
                        c.setdefault("dxf_error", {})[reg] = f"{type(e).__name__}: {e}"
            celdas[clave] = c
    return celdas, svgs, dxfs


# --------------------------------------------------------------------------- HTML


def _leyenda(datos: Datos, celdas: dict[str, Any], glos: list[dict[str, Any]]) -> str:
    vits, lotes = datos.vits(), datos.lotes()
    vr = [v.nombre or v.id for _, v in sorted(vits.items()) if not v.ficticio]
    vf = [v.nombre or v.id for _, v in sorted(vits.items()) if v.ficticio]
    from .verificar import es_conjunto
    lr = [lo.nombre or lo.id for _, lo in sorted(lotes.items()) if not lo.ficticio and not es_conjunto(lo)]
    lm = [lo for _, lo in sorted(lotes.items()) if es_conjunto(lo)]
    comunas_m = sorted({lo.comuna for lo in lm})
    lf = [lo.nombre or lo.id for _, lo in sorted(lotes.items()) if lo.ficticio]
    sf = [lo.nombre or lo.id for _, lo in sorted(lotes.items()) if lo.suelo_ficticio or lo.sanitario.ficticio]
    flags = [c[reg].get("precios_ficticios") for c in celdas.values() if "error" not in c and "general" in c
             for reg in REGIMENES]
    if datos.handoff() is None:
        precios = "no hay precios cargados: los costos aparecen como «sin precio»."
    elif flags and all(f is False for f in flags):
        precios = "del traspaso de los pasos 01–06 (precios históricos reales)."
    else:
        precios = '<span class="ficticio">precios de ejemplo (ficticios)</span>: sirven para ver cómo se arma el costo, no para cotizar.'

    def lista(xs: list[str]) -> str:
        return ", ".join(_e(x) for x in xs) if xs else "ninguno"

    filas = "".join(
        f"<li>{_pill(v, t)} <span>{_e(s)}</span></li>"
        for sem, t, s in SIGNIFICADO_SEMAFORO
        for v in [next(k for k, x in SEMAFORO.items() if x == sem)]
    )
    return f"""<section class="tarjeta" id="leyenda" aria-labelledby="leyenda-t">
<h2 id="leyenda-t">Leyenda</h2>
<div class="dos-col">
<div><h3>Qué significa cada color</h3><ul class="semaforos">{filas}</ul></div>
<div><h3>Qué es real y qué es de ejemplo</h3><ul class="real-ficticio">
<li><strong>Normas</strong>: reales. El plan regulador viene de geoide.minvu.cl y la OGUC de la Biblioteca del Congreso; cada frase trae su fuente.</li>
<li><strong>Viviendas (VIT) reales</strong>: {lista(vr)}. <strong>De ejemplo</strong>: {lista(vf)}.</li>
<li><strong>Lotes reales</strong>: {lista(lr)}. <strong>De ejemplo</strong> <span class="ficticio">ficticio</span>: {lista(lf)}.</li>
<li><strong>Polígonos de proyectos Minvu (geoide)</strong>: {len(lm)} sitios de conjuntos completos, no lotes individuales ({lista(comunas_m)}). El motor prueba una sola vivienda en todo el sitio.</li>
<li><strong>Suelo y factibilidad sanitaria de ejemplo</strong> (inventados para la demostración) en: {lista(sf)}.</li>
<li><strong>Precios</strong>: {precios}</li>
</ul></div>
</div>
</section>"""


def _matriz(datos: Datos, celdas: dict[str, Any]) -> str:
    vits, lotes = datos.vits(), datos.lotes()
    from .verificar import avisos_vit, origen_lote

    def avisos(v) -> str:
        return "".join(f' <span class="aviso-dato" title="{_e(a["detalle"])}">{_e(a["texto"])}</span>' for a in avisos_vit(v))

    cab = "".join(
        f'<th scope="col"><span class="vit-nombre">{_e(v.nombre or v.id)}</span>'
        f'<span class="suave">{_e(v.fabricante or "")}{" · " if v.fabricante else ""}{_e(v.pisos or "?")} pisos · '
        f'{_e(num_es(v.altura_total_m, 2) + " m" if v.altura_total_m else "altura ?")}'
        f'{" · " + _e(v.unidades) + " viv." if v.unidades else ""}</span>'
        f'{" <span class=ficticio>ficticia</span>" if v.ficticio else ""}{avisos(v)}</th>'
        for _, v in sorted(vits.items())
    )
    filas = []
    for lid, lo in sorted(lotes.items()):
        celdas_html = []
        for vid, v in sorted(vits.items()):
            clave = f"{vid}__{lid}"
            c = celdas[clave]
            nombre = f"{v.nombre or vid} en {lo.nombre or lid}"
            if "error" in c:
                celdas_html.append(
                    f'<td><button type="button" class="celda" data-clave="{_e(clave)}" aria-controls="detalle" '
                    f'aria-expanded="false" aria-label="{_e(nombre)}: error al evaluar">{_pill(None, "Error")}'
                    f'<span class="motivo">{_e(c["error"])}</span></button></td>')
                continue
            ver = c["veredictos"]
            aria = (f"{nombre}. Norma general: {VEREDICTO_TXT[ver['general']].lower()} ({c['motivos']['general']}). "
                    f"Art. 6.2.9: {VEREDICTO_TXT[ver['art_6_2_9']].lower()} ({c['motivos']['art_6_2_9']}).")
            tamb = c.get("tambien") or {}
            filas_sem = "".join(
                f'<span class="fila-sem"><span class="reg">{REGIMEN_CORTO[reg]}</span>{_pill(ver[reg])}</span>'
                f'<span class="motivo">{_e(c["motivos"][reg])}</span>'
                + (f'<span class="motivo tambien" title="También: lo que el veredicto no muestra">{_e(tamb[reg])}</span>'
                   if tamb.get(reg) else "")
                for reg in REGIMENES
            )
            celdas_html.append(
                f'<td><button type="button" class="celda" data-clave="{_e(clave)}" aria-controls="detalle" '
                f'aria-expanded="false" aria-label="{_e(aria)}">{filas_sem}</button></td>')
        ol = origen_lote(lo)
        tip = _e(ol["fuente"] or ol["nota"] or "")
        enlace = (f' <a class="fuente-lote" href="{_e(ol["url"])}" target="_blank" rel="noopener">fuente</a>'
                  if ol.get("url") else "")
        badges = (f' <span class="{"ficticio" if ol["tipo"] == "ficticio" else "real"}" title="{tip}">{_e(ol["etiqueta"])}</span>'
                  + (f' <span class="aviso-dato" title="{_e(ol["nota_escala"])}">sitio de un conjunto</span>'
                     if ol.get("escala") == "conjunto" else "")
                  + (" <span class=aviso-dato>esquina</span>" if len(lo.frentes_aristas) > 1 else "") + enlace)
        sup = ""
        try:
            from shapely.geometry import Polygon

            sup = f" · {Polygon(lo.poligono).area:,.0f} m²".replace(",", ".")
        except Exception:
            sup = ""
        filas.append(
            f'<tr><th scope="row"><span class="lote-nombre">{_e(lo.nombre or lid)}</span>{badges}'
            f'<span class="suave">{_e(lo.comuna or "")} · zona {_e(lo.zona or "sin dato")}{_e(sup)}</span></th>'
            f'{"".join(celdas_html)}</tr>')
    return f"""<section class="tarjeta" id="matriz" aria-labelledby="matriz-t">
<h2 id="matriz-t">Cada vivienda en cada lote</h2>
<p class="suave">Una fila por lote, una columna por vivienda. Cada casilla trae dos semáforos: con la norma general y con la densificación predial (art. 6.2.9). Haz clic (o Enter) para ver el detalle.</p>
<div class="tabla-scroll"><table class="matriz">
<thead><tr><th scope="col">Lote</th>{cab}</tr></thead>
<tbody>{"".join(filas)}</tbody>
</table></div>
</section>"""


def _glosario_html(glos: list[dict[str, Any]]) -> str:
    items = "".join(
        f'<dt id="glos-t-{g["clave"]}">{_e(g["nombre"])}</dt><dd id="glos-{g["clave"]}">{_e(g["definicion"])}'
        f'{"" if g["nuestra"] else " <span class=suave>(OGUC, definiciones)</span>"}</dd>'
        for g in glos
    )
    return f"""<section class="tarjeta" id="glosario" aria-labelledby="glosario-t">
<h2 id="glosario-t">Glosario</h2>
<p class="suave">Las palabras subrayadas con puntos en la página muestran esta definición al pasar el mouse o al llegar con el teclado.</p>
<dl class="glosario">{items}</dl>
</section>"""


_DETALLE = """<section class="tarjeta" id="detalle" hidden tabindex="-1" aria-labelledby="det-titulo" aria-live="polite">
<div class="det-cab"><div><h2 id="det-titulo"></h2><p id="det-sub" class="suave"></p></div>
<button type="button" id="det-cerrar" class="boton">Cerrar <span aria-hidden="true">✕</span></button></div>
<div class="regimenes" role="group" aria-label="Régimen normativo">
<button type="button" class="boton reg-boton" data-reg="general" aria-pressed="true">Norma general <span class="reg-ver" data-ver="general"></span></button>
<button type="button" class="boton reg-boton" data-reg="art_6_2_9" aria-pressed="false">Densificación predial (art. 6.2.9) <span class="reg-ver" data-ver="art_6_2_9"></span></button>
</div>
<div id="det-autocad" class="det-autocad" aria-label="AutoCAD"></div>
<p id="det-comparacion" class="comparacion"></p>
<div class="vistas" role="group" aria-label="Vista del dibujo">
<button type="button" class="boton vista-boton" data-vista="planta" aria-pressed="true">Planta (desde arriba)</button>
<button type="button" class="boton vista-boton" data-vista="iso" aria-pressed="false">Vista 3D (isométrica)</button>
</div>
<figure class="figura" id="fig-planta"><figcaption>Planta: el lote visto desde arriba, con el norte arriba. Debajo, cortes con las rasantes y la lista de chequeos tal como sale en el plano.</figcaption><div id="det-planta" class="lienzo"></div></figure>
<figure class="figura" id="fig-iso" hidden><figcaption>Vista isométrica (3D): la casa con sus pisos, el volumen donde se puede construir y las rasantes. Lo rojo no cumple.</figcaption><div id="det-iso" class="lienzo"></div></figure>
<div id="det-cuerpo"></div>
</section>"""

CSS = """
:root{--terracota:#C4502F;--grafito:#1E2227;--mortero:#F4EFE8;--alerta:#F2B134;--plano:#2F6FDE;--verde:#2E8B57;--gris:#6B7079;--rojo:#D62828;--confirmar:#8A6D1E;
--fondo:#F4EFE8;--tarjeta:#FFFFFF;--texto:#1E2227;--suave:#5B6068;--borde:#E4DED5;--nb-tinta:#1E2227;--nb-halo:#FFFFFF;
--mono:'JetBrains Mono',ui-monospace,SFMono-Regular,Menlo,Consolas,'DejaVu Sans Mono',monospace;
--sans:Inter,system-ui,-apple-system,'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif}
@media (prefers-color-scheme:dark){:root{--fondo:#1E2227;--tarjeta:#272C32;--texto:#F4EFE8;--suave:#B9B3AA;--borde:#3A4048;--nb-tinta:#F4EFE8;--nb-halo:#1E2227}}
*{box-sizing:border-box}
body{margin:0;background:var(--fondo);color:var(--texto);font:16px/1.55 var(--sans)}
main{max-width:1320px;margin:0 auto;padding:24px 20px 60px}
h1,h2,h3,h4{font-family:var(--mono);line-height:1.2;margin:.2em 0 .5em}
h1{font-size:30px;color:var(--terracota)} h2{font-size:21px} h3{font-size:16px} h4{font-size:15px;margin:0 0 .4em}
a{color:var(--plano)} .suave{color:var(--suave)}
.tarjeta{background:var(--tarjeta);border:1px solid var(--borde);border-radius:14px;padding:18px 22px;margin:18px 0}
.intro p{margin:.25em 0;font-size:17px}
.dos-col{display:grid;grid-template-columns:1fr 1fr;gap:24px}
@media (max-width:900px){.dos-col{grid-template-columns:1fr}}
ul.semaforos,ul.real-ficticio{list-style:none;padding:0;margin:0}
ul.semaforos li,ul.real-ficticio li{margin:.45em 0}
.sem{display:inline-flex;align-items:center;gap:6px;border-radius:999px;padding:1px 10px;font-weight:700;font-size:13.5px;color:#FFFFFF;white-space:nowrap}
.sem-verde{background:var(--verde)} .sem-amarillo{background:var(--alerta);color:#1E2227} .sem-azul{background:var(--plano)}
.sem-gris{background:var(--gris)} .sem-rojo{background:var(--terracota)} .sem-error{background:#7A1F1F}
.ficticio{display:inline-block;background:var(--alerta);color:#1E2227;font-size:12px;font-weight:700;border-radius:6px;padding:0 6px;vertical-align:middle}
.tabla-scroll{overflow-x:auto}
table.matriz{border-collapse:separate;border-spacing:0;width:100%;min-width:560px}
.matriz th,.matriz td{border-bottom:1px solid var(--borde);padding:10px;text-align:left;vertical-align:top}
.matriz thead th{position:sticky;top:0;background:var(--tarjeta);z-index:1;font-family:var(--mono);font-size:14px}
.matriz th span,.matriz td span.motivo{display:block}
.matriz th span.ficticio{display:inline-block;margin:2px 0}
.vit-nombre,.lote-nombre{font-weight:700}
.matriz th .suave{font-size:13px;font-family:var(--sans);font-weight:400}
button.celda{font:inherit;color:inherit;background:transparent;text-align:left;cursor:pointer;display:flex;flex-direction:column;gap:3px;padding:8px 10px;border-radius:10px;border:2px solid var(--borde);width:100%;min-width:220px}
button.celda:hover{border-color:var(--plano)}
button.celda:focus-visible,.boton:focus-visible,.nb-termino:focus-visible{outline:3px solid var(--plano);outline-offset:2px}
button.celda[aria-expanded=true]{border-color:var(--terracota);box-shadow:0 0 0 2px var(--terracota) inset}
.fila-sem{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.reg{font-family:var(--mono);font-size:12px;min-width:74px;color:var(--suave)}
.motivo{font-size:12.5px;color:var(--suave);margin:0 0 4px 82px}
.motivo.tambien{color:#8A5A00;font-weight:600;margin-top:-2px}
.aviso-dato{display:inline-block;font-size:11px;font-weight:700;padding:1px 7px;border-radius:9px;background:#F2B13433;color:#8A5A00;border:1px solid #F2B134;margin:2px 2px 0 0}
.real{display:inline-block;font-size:11px;font-weight:700;padding:1px 7px;border-radius:9px;background:#2F6FDE1F;color:#1F4FA8;border:1px solid #2F6FDE80}
.fuente-lote{font-size:11px}
.boton{font:inherit;font-weight:600;cursor:pointer;border:1px solid var(--borde);background:var(--tarjeta);color:var(--texto);border-radius:999px;padding:6px 14px}
.det-cab{display:flex;justify-content:space-between;gap:16px;align-items:flex-start}
.regimenes{display:flex;gap:10px;flex-wrap:wrap;margin:10px 0}
.reg-boton[aria-pressed=true]{border-color:var(--terracota);box-shadow:0 0 0 2px var(--terracota) inset}
.comparacion{font-size:16.5px;border-left:4px solid var(--alerta);padding:4px 12px;margin:12px 0}
.vistas{display:flex;gap:10px;flex-wrap:wrap;margin:6px 0 10px}
.vista-boton[aria-pressed=true]{border-color:var(--plano);box-shadow:0 0 0 2px var(--plano) inset}
.figura{margin:0;border:1px solid var(--borde);border-radius:12px;padding:10px;color:var(--nb-tinta)}
.figura figcaption{font-size:13.5px;color:var(--suave);margin-bottom:6px}
.lienzo svg{width:100%;height:auto;display:block}
.lienzo .vacio{padding:40px 10px;text-align:center;color:var(--suave)}
ul.chequeos{list-style:none;padding:0;margin:0}
ul.chequeos li{display:grid;grid-template-columns:30px 1fr;gap:8px;margin:10px 0}
.icono{width:24px;height:24px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;color:#FFFFFF;font-weight:800;font-size:14px}
.est-cumple{background:var(--verde)} .est-no_cumple{background:var(--rojo)} .est-requiere_complemento{background:var(--alerta);color:#1E2227}
.est-sin_dato{background:var(--gris)} .est-por_confirmar{background:var(--confirmar)}
.estado{font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:.04em;color:var(--suave);margin-left:6px}
.fuente{display:block;font-size:13px;color:var(--suave)}
.fichas{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:14px}
.ficha{border:1px solid var(--borde);border-radius:12px;padding:12px 14px}
.ficha ul{padding-left:18px;margin:.4em 0} .ficha li{margin:.35em 0}
.costo{font-weight:700;color:var(--terracota)}
details summary{cursor:pointer;color:var(--suave);font-size:13.5px}
.ficha details p{margin:.3em 0}
.etiqueta{display:inline-block;font-size:11.5px;border:1px solid var(--borde);border-radius:6px;padding:0 5px;margin-left:4px;color:var(--suave)}
.descargas a{display:inline-block;margin:4px 12px 4px 0;font-weight:600}
.nb-termino{border-bottom:1.5px dotted currentColor;cursor:help;position:relative}
.nb-termino:hover::after,.nb-termino:focus::after{content:attr(data-def);position:absolute;left:0;top:calc(100% + 4px);z-index:20;width:min(340px,80vw);background:#1E2227;color:#F4EFE8;border:1px solid #5B6068;padding:8px 10px;border-radius:8px;font:400 13px/1.45 var(--sans);text-transform:none;letter-spacing:0;box-shadow:0 6px 20px rgba(0,0,0,.25);white-space:normal}
dl.glosario dt{font-family:var(--mono);font-weight:700;margin-top:10px}
dl.glosario dd{margin:2px 0 0 0}
.aviso{background:var(--alerta);color:#1E2227;border-radius:8px;padding:6px 10px}
.det-autocad{display:flex;flex-wrap:wrap;gap:6px 10px;align-items:center;margin:8px 0;padding:8px 12px;border:1px dashed var(--borde);border-radius:12px}
.nb-acad-abrir[disabled]{opacity:.5;cursor:not-allowed}
.nb-acad-pill{border-radius:999px;padding:1px 10px;font-size:13px;font-weight:700;color:#FFFFFF;background:var(--gris)}
.nb-acad-pill[data-estado=listo],.nb-acad-pill[data-estado=dibujado]{background:var(--plano)}
.nb-acad-pill[data-estado=esperando]{background:var(--alerta);color:#1E2227}
.nb-acad-pill[data-estado=error]{background:var(--rojo)}
.nb-acad-ahora{flex-basis:100%;font-size:13.5px;color:var(--suave)}
.nb-acad-ahora:empty{display:none}
.nb-acad-enlace{font-size:13px;color:var(--suave)}
"""

CLIENTE_AUTOCAD_JS = r"""
/* NextBrick · cliente del puente local de AutoCAD (cad/autocad/puente.py, http://127.0.0.1:8765).
   Autocontenido: se pega tal cual en cualquier página. Otra dirección: window.NB_AUTOCAD_URL = '...'.
   NBAutoCAD.montar(elemento, () => ({vit, lote, regimen})) pone el botón «Abrir en AutoCAD», el estado
   del puente y la línea «AutoCAD muestra ahora: …». Si el puente está apagado, solo dice «puente apagado».
   Mientras AutoCAD trabaja, muestra cada paso (paso_txt: «Abriendo AutoCAD… → Cargando NextBrick… →
   Dibujando… → Ya está dibujado · AutoCAD quedó escuchando», con puente.py --un-clic). */
(function(g){
'use strict';
var VER = {cabe:'CABE', cabe_con_complementos:'CABE CON COMPLEMENTOS', cabe_sujeto_a_confirmacion:'CABE, SUJETO A CONFIRMAR',
           no_cabe:'NO CABE', faltan_datos:'FALTAN DATOS'};
var REG = {general:'norma general', art_6_2_9:'densificación predial (art. 6.2.9)'};
function base(){ return String(g.NB_AUTOCAD_URL || 'http://127.0.0.1:8765').replace(/\/+$/, ''); }
function pedir(metodo, ruta, cuerpo){
  var ctl = typeof AbortController === 'function' ? new AbortController() : null;
  var t = ctl ? setTimeout(function(){ ctl.abort(); }, 3000) : null;
  var op = {method: metodo, signal: ctl ? ctl.signal : undefined};
  if(cuerpo !== undefined){ op.headers = {'Content-Type': 'application/json'}; op.body = JSON.stringify(cuerpo); }
  return fetch(base() + ruta, op).then(function(r){
    return r.json().then(function(j){ if(!r.ok || !j.ok) throw new Error(j.error || ('HTTP ' + r.status)); return j; });
  }).finally(function(){ if(t) clearTimeout(t); });
}
var A = {
  estado: function(){ return pedir('GET', '/autocad/estado'); },
  dibujar: function(vit, lote, regimen, posicion){
    var c = {vit: vit, lote: lote};
    if(regimen) c.regimen = regimen;
    if(posicion) c.posicion = posicion;
    return pedir('POST', '/autocad/dibujar', c);
  },
  verificar: function(){ return pedir('POST', '/autocad/verificar', {}); },
  mover: function(m){ return pedir('POST', '/autocad/mover', m); },
  /* abrir: como dibujar, pero si AutoCAD no está escuchando lo abre con la lámina (ver «El enlace»). */
  abrir: function(vit, lote, regimen, posicion){
    var c = {vit: vit, lote: lote};
    if(regimen) c.regimen = regimen;
    if(posicion) c.posicion = posicion;
    return pedir('POST', '/autocad/abrir', c);
  },
  /* enlace: lo mismo como dirección, para un <a href>, una presentación o un correo (GET /autocad/abrir). */
  enlace: function(vit, lote, regimen){
    var u = base() + '/autocad/abrir?vit=' + encodeURIComponent(vit) + '&lote=' + encodeURIComponent(lote);
    if(regimen) u += '&regimen=' + encodeURIComponent(regimen);
    if(/^https?:/.test(String(g.location && g.location.href))) u += '&volver=' + encodeURIComponent(g.location.href);
    return u;
  },
  pendiente: function(id){ return pedir('GET', '/autocad/pendiente/' + encodeURIComponent(id)); },
  /* esperar: hasta que AutoCAD lo dibuje (o falle); alPaso(p) recibe cada vuelta, con p.paso y p.paso_txt. Si ya
     está dibujado pero el puente todavía deja AutoCAD escuchando (paso «escuchando»), sigue un poco más. */
  esperar: function(id, max, alPaso){
    var t0 = Date.now();
    return new Promise(function(ok, mal){
      (function vuelta(){
        A.pendiente(id).then(function(p){
          if(alPaso) alPaso(p);
          if(p.estado !== 'pendiente' && p.paso !== 'escuchando') ok(p);
          else if(Date.now() - t0 > (max || 300000)) mal(new Error(p.paso_txt || 'AutoCAD todavía no lo toma'));
          else setTimeout(vuelta, 800);
        }, mal);
      })();
    });
  },
  veredicto: function(v){ return VER[v] || v || ''; },
  texto: function(u){
    return (u.vit_nombre || u.vit) + ' en ' + (u.lote_nombre || u.lote) + ', ' + (REG[u.regimen] || u.regimen) +
           ': ' + A.veredicto(u.veredicto);
  },
  montar: function(el, obtener){
    if(!el) return null;
    el.innerHTML = '<button type="button" class="boton nb-acad-abrir" disabled>Abrir en AutoCAD</button> ' +
      '<span class="nb-acad-pill" data-estado="apagado" title="Inicie el puente: cd cad &amp;&amp; uv run python autocad/puente.py">puente apagado</span>' +
      '<span class="nb-acad-ahora" aria-live="polite"></span>' +
      '<a class="nb-acad-enlace" hidden target="_blank" rel="noopener">o copie este enlace</a>';
    var boton = el.querySelector('.nb-acad-abrir'), pill = el.querySelector('.nb-acad-pill');
    var ahora = el.querySelector('.nb-acad-ahora'), enlace = el.querySelector('.nb-acad-enlace');
    var esperando = null, escuchando = false;
    function pill_(estado, txt){ pill.setAttribute('data-estado', estado); pill.textContent = txt; }
    function poner_enlace(){
      var q = obtener && obtener();
      enlace.hidden = !q;
      if(q) enlace.href = A.enlace(q.vit, q.lote, q.regimen);
    }
    function refrescar(){
      if(document.hidden || el.offsetParent === null) return;
      A.estado().then(function(s){
        boton.disabled = false; escuchando = !!s.escuchando; poner_enlace();
        if(!esperando) pill_(s.ultimo ? 'dibujado' : 'listo', s.ultimo ? 'dibujado: ' + A.veredicto(s.ultimo.veredicto) : 'puente listo');
        pill.title = s.que_hacer || '';
        ahora.textContent = (s.desactualizado ? s.que_hacer + ' ' : '') + (s.ultimo ? 'AutoCAD muestra ahora: ' + A.texto(s.ultimo) :
          (s.autocad_cargado ? 'AutoCAD todavía no muestra nada de NextBrick.' :
           (s.que_hacer || 'Falta cargar nextbrick.lsp en AutoCAD (APPLOAD).')));
      }, function(){
        boton.disabled = true; esperando = null; pill_('apagado', 'puente apagado'); ahora.textContent = '';
        enlace.hidden = true;
      });
    }
    boton.addEventListener('click', function(){
      var q = obtener && obtener();
      if(!q) return;
      boton.disabled = true;
      /* AutoCAD escuchando: el pedido de siempre; si no, abrir (que abre AutoCAD con la lámina si hace falta) */
      (escuchando ? A.dibujar : A.abrir)(q.vit, q.lote, q.regimen, q.posicion).then(function(r){
        var abierto = r.accion === 'abierto', solo = !!r.un_clic;  /* abrió la lámina / el puente carga NextBrick */
        esperando = r.pendiente_id;
        pill_('esperando', solo ? 'enviado a AutoCAD' : abierto ? 'abriendo AutoCAD' :
              (/NBESCUCHA|Enviado/.test(r.instruccion) ? 'enviado a AutoCAD' :
               (r.estado_autocad === 'cargado' ? 'esperando NBRUN' : 'falta NextBrick')));
        ahora.textContent = String(r.paso_txt || r.instruccion).replace(/\.?$/, '.');
        boton.disabled = false;
        return A.esperar(r.pendiente_id, abierto && !solo ? 90000 : 300000, function(p){
          if(esperando !== r.pendiente_id || !p.paso_txt) return;
          if(p.paso === 'error') pill_('error', 'no se pudo');
          ahora.textContent = p.paso_txt;
        }).then(function(p){
          if(esperando !== r.pendiente_id) return;
          esperando = null;
          if(p.estado === 'dibujado'){
            pill_('dibujado', 'dibujado: ' + A.veredicto((p.resultado || {}).veredicto));
            if(p.paso_txt) ahora.textContent = p.paso_txt + '.';
          }
          else { pill_('error', 'no se dibujó'); ahora.textContent = p.error || ''; }
          setTimeout(refrescar, 4000);
        }, function(e){
          if(esperando !== r.pendiente_id) return;
          esperando = null;
          if(!abierto || solo){ pill_('error', 'no se pudo'); ahora.textContent = e.message; return; }
          pill_('dibujado', 'abierto en AutoCAD');
          ahora.textContent = 'AutoCAD abrió la lámina (' + A.veredicto(r.veredicto) + '). Para moverla y verificarla ahí, ' +
            'cargue nextbrick.lsp (APPLOAD), escriba NBESCUCHA y use NBMUEVE.';
        });
      }).catch(function(e){ boton.disabled = false; esperando = null; pill_('error', 'error'); ahora.textContent = e.message; });
    });
    refrescar();
    setInterval(refrescar, 4000);
    return {refrescar: refrescar};
  }
};
g.NBAutoCAD = A;
})(window);
"""

JS = r"""
(function(){
'use strict';
const D = JSON.parse(document.getElementById('nb-datos').textContent);
const SEM = {cabe:'verde',cabe_con_complementos:'amarillo',cabe_sujeto_a_confirmacion:'azul',faltan_datos:'gris',no_cabe:'rojo'};
const ICO = {verde:'✓',amarillo:'+',azul:'!',gris:'?',rojo:'✗',error:'⚠'};
const VER = D.veredicto_txt;
const EST = {cumple:['✓','cumple'],no_cumple:['✗','no cumple'],requiere_complemento:['+','requiere complemento'],sin_dato:['?','sin dato'],por_confirmar:['!','por confirmar']};
const TCOND = D.titulo_condicion;
const cache = {};
let actual = null, regActual = 'general', botonActual = null, vistaActual = 'planta';
const MODO = {automatico:'automático', mejor_esfuerzo:'no cabe: se muestra la mejor posición posible', manual:'puesta a mano', dxf:'leída de un DXF'};

function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
const formas = []; const porForma = {};
D.glosario.forEach(g=>g.formas.forEach(f=>{formas.push(f); porForma[f.toLowerCase()] = g;}));
formas.sort((a,b)=>b.length-a.length);
const rx = new RegExp('(?<![\\p{L}])(' + formas.map(f=>f.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')).join('|') + ')(?![\\p{L}])','giu');
function glosar(s){
  return esc(s).replace(rx, m=>{const g = porForma[m.toLowerCase()]; return g ? '<span class="nb-termino" tabindex="0" data-def="'+esc(g.definicion)+'" aria-describedby="glos-'+g.clave+'">'+m+'</span>' : m;});
}
function pill(v, txt){const s = SEM[v]||'error'; return '<span class="sem sem-'+s+'"><span aria-hidden="true">'+ICO[s]+'</span> '+esc(txt||VER[v]||'Error')+'</span>';}
function fuente(f){ if(!f || !(f.texto||f.url)) return ''; const t = esc(f.texto||'fuente'); return '<span class="fuente">Fuente: '+(f.url ? '<a href="'+esc(f.url)+'" target="_blank" rel="noopener">'+t+'</a>' : t)+'</span>'; }
function num(n,d){return Number(n).toLocaleString('es-CL',{maximumFractionDigits:d==null?1:d});}
function ficticios(r){return r.precios_ficticios !== false;}
function etiquetaPrecio(r){return ficticios(r) ? ' <span class="ficticio">precios de ejemplo (ficticios)</span>' : '';}
function costo(uf, clp, r){ if(uf==null) return null; let s = num(uf)+' UF'; if(clp!=null) s += ' (≈ $'+num(clp,0)+')'; return s; }

function chequeo(c, titulo){
  const e = EST[c.estado]||['·',c.estado];
  return '<li><span class="icono est-'+esc(c.estado)+'" aria-hidden="true">'+e[0]+'</span><div><strong>'+glosar(titulo)+'</strong><span class="estado">'+esc(e[1])+'</span><br>'+glosar(c.frase||'')+fuente(c.fuente)+'</div></li>';
}

function fichaHtml(f, r){
  let h = '<article class="ficha"><h4>'+glosar(f.titulo||f.id)+'</h4>';
  if(f.motivo) h += '<p>'+glosar(f.motivo)+'</p>';
  if(f.gatillo==='opcional') h += '<p class="suave">Opcional: alternativa más verde que no exige el lote.</p>';
  const c = costo(f.costo_minimo_uf, null, r);
  if(c) h += '<p class="costo">Desde '+c+etiquetaPrecio(r)+'</p>';
  else if(f.gatillo==='revision_obligatoria') h += '<p class="costo">Hay que revisarlo con un especialista.</p>';
  else h += '<p class="costo">Sin precio todavía.</p>';
  if(f.nota_costo) h += '<p class="suave">'+glosar(f.nota_costo)+'</p>';
  if(f.combinacion_mas_barata && f.combinacion_mas_barata.length){
    const nom = {}; (f.alternativas||[]).forEach(a=>nom[a.id]=a.titulo||a.id);
    h += '<p>Lo más barato: <strong>'+f.combinacion_mas_barata.map(id=>esc(nom[id]||id)).join(' + ')+'</strong></p>';
  }
  const items = ((f.lo_que_agrega_el_lote||{}).items||[]).filter(i=>i.aplica!=='no_aplica');
  if(items.length){ h += '<p><strong>Lo que agrega el lote siempre:</strong></p><ul>'+items.map(i=>'<li>'+glosar(i.texto||i.id)+(i.aplica==='falta_dato'?' <span class="etiqueta">falta dato</span>':'')+(i.costo_uf!=null&&i.costo_uf>0?' · '+num(i.costo_uf)+' UF':'')+'</li>').join('')+'</ul>'; }
  const alts = f.alternativas||[];
  if(alts.length){
    h += '<p><strong>Alternativas:</strong></p><ul>';
    alts.forEach(a=>{
      let li = '<li><strong>'+glosar(a.titulo||a.id)+'</strong>';
      if(a.mas_verde) li += ' <span class="etiqueta">más verde</span>';
      if(a.opcional) li += ' <span class="etiqueta">opcional</span>';
      if(a.aplica==='falta_dato') li += ' <span class="etiqueta">falta dato</span>';
      const ca = costo(a.costo_uf, a.costo_clp, r);
      li += ca ? ' · '+ca : (a.nota_costo ? ' · <span class="suave">'+glosar(a.nota_costo)+'</span>' : '');
      if(a.notas_aplica && a.notas_aplica.length) li += '<br><span class="suave">'+a.notas_aplica.map(glosar).join('; ')+'</span>';
      if(a.que_cambia || a.fuente) li += '<details><summary>Qué cambia y fuente</summary>'+(a.que_cambia ? '<p>'+glosar(a.que_cambia)+'</p>' : '')+fuente(a.fuente)+'</details>';
      li += '</li>';
      h += li;
    });
    h += '</ul>';
  }
  const adv = (f.advertencias||[]).filter(a=>a.texto);
  if(adv.length) h += '<details><summary>Advertencias ('+adv.length+')</summary>'+adv.map(a=>'<p class="suave">⚠ '+glosar(a.texto)+'</p>'+fuente(a.fuente)).join('')+'</details>';
  return h + '</article>';
}

function enlacesDxf(celda){
  const regs = [['general','norma general'],['art_6_2_9','art. 6.2.9']];
  let h = '<h3>Descargar para CAD</h3><p class="descargas">';
  regs.forEach(([reg,txt])=>{
    let url = null;
    if(D.modo==='api') url = D.base_api+'/dxf?vit='+encodeURIComponent(celda.vit)+'&lote='+encodeURIComponent(celda.lote)+'&regimen='+reg;
    else if(celda.dxf && celda.dxf[reg]) url = celda.dxf[reg];
    if(url) h += '<a href="'+esc(url)+'" download>DXF ('+txt+')</a>';
  });
  return h + '<br><span class="suave">Capas NB-LOTE, NB-HUELLA, NB-ANTEJARDIN, NB-DISTANCIAMIENTO, NB-RASANTE, NB-FALLA, NB-COTA y NB-NOTA, en metros.</span></p>';
}

function svgDe(celda, reg, vista){
  if(D.modo==='api'){ const r = celda[reg]||{}; return vista==='planta' ? r.svg : r.svg_isometrico; }
  const t = document.getElementById('svg__'+celda.vit+'__'+celda.lote+'__'+reg+'__'+vista);
  return t ? t.innerHTML : null;
}

function pintar(){
  const c = actual; if(!c) return;
  const reg = regActual; const r = c[reg];
  const v = D.vits[c.vit]||{}, l = D.lotes[c.lote]||{};
  document.getElementById('det-titulo').textContent = (v.nombre||c.vit)+' en '+(l.nombre||c.lote);
  document.getElementById('det-sub').textContent = [l.comuna, l.zona ? 'zona '+l.zona : null, v.ficticio ? 'VIT de ejemplo' : null, l.ficticio ? 'lote de ejemplo' : null].filter(Boolean).join(' · ');
  document.querySelectorAll('.reg-boton').forEach(b=>b.setAttribute('aria-pressed', String(b.dataset.reg===reg)));
  document.querySelectorAll('.reg-ver').forEach(s=>{ s.innerHTML = c.veredictos ? pill(c.veredictos[s.dataset.ver]) : ''; });
  document.getElementById('det-comparacion').innerHTML = c.comparacion ? glosar(c.comparacion) : '';
  const planta = svgDe(c, reg, 'planta'), iso = svgDe(c, reg, 'iso');
  document.getElementById('det-planta').innerHTML = planta || '<p class="vacio">Planta no disponible.</p>';
  const isoErr = c.iso_error && c.iso_error[reg];
  document.getElementById('det-iso').innerHTML = iso || '<p class="vacio">Vista isométrica no disponible'+(isoErr ? ': '+esc(isoErr) : '.')+'</p>';
  if(!r){ document.getElementById('det-cuerpo').innerHTML = '<p class="aviso">'+esc(c.error||'Sin resultado.')+'</p>'; return; }
  let h = r.titular ? '<p class="titular"><strong>'+glosar(r.titular)+'</strong></p>' : '';
  const marcas = (r.avisos_vit||[]).map(a=>'<span class="aviso-dato" title="'+esc(a.detalle)+'">'+esc(a.texto)+'</span>');
  const ol = r.origen_lote;
  if(ol) marcas.push('<span class="'+(ol.tipo==='ficticio'?'ficticio':'real')+'" title="'+esc(ol.fuente||ol.nota||'')+'">'+esc(ol.etiqueta)+'</span>'+(ol.escala==='conjunto' ? ' <span class="aviso-dato">'+esc(ol.nota_escala)+'</span>' : '')+(ol.url ? ' <a class="fuente-lote" href="'+esc(ol.url)+'" target="_blank" rel="noopener">fuente</a>' : ''));
  if(marcas.length) h += '<p class="marcas">'+marcas.join(' ')+'</p>';
  (r.avisos_vit||[]).forEach(a=>{ h += '<p class="suave">'+glosar(a.detalle)+'</p>'; });
  const ret = (r.emplazamiento||{}).retiros_m;
  if(ret) h += '<p><strong>Dónde quedó la casa</strong> ('+esc(MODO[r.emplazamiento.modo]||r.emplazamiento.modo||'')+'): '+Object.keys(ret).map(k=>esc(k)+' '+num(ret[k],2)+' m').join(' · ')+'.</p>';
  const grupos = [['plan_regulador', reg==='general' ? 'Plan regulador y OGUC' : 'Normas que rigen (art. 6.2.9 y OGUC)'],['aprobacion_vit','Aprobación de la VIT']];
  grupos.forEach(([g,t])=>{ const cs = (r.chequeos||[]).filter(x=>x.grupo===g); if(cs.length) h += '<h3>'+esc(t)+'</h3><ul class="chequeos">'+cs.map(x=>chequeo(x, x.titulo)).join('')+'</ul>'; });
  if(r.condiciones_regimen && r.condiciones_regimen.length) h += '<h3>Condiciones del art. 6.2.9</h3><ul class="chequeos">'+r.condiciones_regimen.map(x=>chequeo(x, TCOND[x.id]||x.texto||x.id)).join('')+'</ul>';
  if(r.no_aplican && r.no_aplican.length) h += '<p class="suave"><strong>No se aplican con el art. 6.2.9:</strong> '+r.no_aplican.map(n=>glosar(n.titulo||n.id)).join(', ')+'.</p>';
  const fichas = r.fichas||[];
  h += '<h3>Lo que este lote le agrega a la VIT</h3>';
  if(fichas.length){
    h += '<div class="fichas">'+fichas.map(f=>fichaHtml(f, r)).join('')+'</div>';
    const tot = costo(r.costo_complementos_uf, r.costo_complementos_clp, r);
    h += '<p class="costo">Costo de complementos: '+(tot ? tot+etiquetaPrecio(r) : 'sin precio para todas las fichas todavía')+'</p>';
    if(r.nota_costo) h += '<p class="suave">'+glosar(r.nota_costo)+'</p>';
  } else h += '<p>Nada: la VIT se construye tal como fue aprobada.</p>';
  h += enlacesDxf(c);
  if(r.observaciones && r.observaciones.length) h += '<details><summary>Notas del motor ('+r.observaciones.length+')</summary><ul>'+r.observaciones.map(o=>'<li>'+glosar(o)+'</li>').join('')+'</ul></details>';
  if(r.no_revisado && r.no_revisado.length) h += '<details class="no-revisado"><summary>Lo que el motor no revisa ('+r.no_revisado.length+')</summary><p class="suave">«Cabe» no quiere decir «cumple todo»: esto queda para el proyecto y la Dirección de Obras.</p><ul>'+r.no_revisado.map(o=>'<li>'+glosar(o.texto)+'</li>').join('')+'</ul></details>';
  document.getElementById('det-cuerpo').innerHTML = h;
}

function abrir(boton){
  const clave = boton.dataset.clave;
  if(botonActual) botonActual.setAttribute('aria-expanded','false');
  botonActual = boton; boton.setAttribute('aria-expanded','true');
  const det = document.getElementById('detalle'); det.hidden = false;
  const listo = c=>{ actual = c; pintar(); det.scrollIntoView({behavior:'smooth', block:'start'}); det.focus({preventScroll:true}); if(acad) acad.refrescar(); };
  if(D.modo==='api'){
    const base = D.celdas[clave];
    if(cache[clave]) return listo(cache[clave]);
    actual = null;
    document.getElementById('det-titulo').textContent = 'Calculando…';
    document.getElementById('det-cuerpo').innerHTML = '';
    fetch(D.base_api + '/verificar', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({vit: base.vit, lote: base.lote, regimen:'ambos'})})
      .then(r=>{ if(!r.ok) throw new Error('HTTP '+r.status); return r.json(); })
      .then(j=>{ const c = Object.assign({}, j, {vit: base.vit, lote: base.lote}); cache[clave] = c; listo(c); })
      .catch(e=>{ listo({vit: base.vit, lote: base.lote, veredictos: base.veredictos, error: 'No se pudo pedir el detalle a la API: '+e.message}); });
  } else listo(D.celdas[clave]);
}

// AutoCAD (puente local, opcional): «Abrir en AutoCAD» dibuja la casilla abierta con el régimen elegido
const acad = window.NBAutoCAD ? window.NBAutoCAD.montar(document.getElementById('det-autocad'),
  ()=> actual ? {vit: actual.vit, lote: actual.lote, regimen: regActual} : null) : null;
document.querySelectorAll('button.celda').forEach(b=>b.addEventListener('click', ()=>abrir(b)));
document.querySelectorAll('.reg-boton').forEach(b=>b.addEventListener('click', ()=>{ regActual = b.dataset.reg; pintar(); }));
function mostrarVista(){
  document.querySelectorAll('.vista-boton').forEach(b=>b.setAttribute('aria-pressed', String(b.dataset.vista===vistaActual)));
  document.getElementById('fig-planta').hidden = vistaActual !== 'planta';
  document.getElementById('fig-iso').hidden = vistaActual !== 'iso';
}
document.querySelectorAll('.vista-boton').forEach(b=>b.addEventListener('click', ()=>{ vistaActual = b.dataset.vista; mostrarVista(); }));
function cerrar(){ document.getElementById('detalle').hidden = true; if(botonActual){ botonActual.setAttribute('aria-expanded','false'); botonActual.focus(); } }
document.getElementById('det-cerrar').addEventListener('click', cerrar);
document.addEventListener('keydown', e=>{ if(e.key==='Escape' && !document.getElementById('detalle').hidden) cerrar(); });
})();
"""


def _intro(glos: list[dict[str, Any]], modo: str) -> str:
    lineas = [
        "Cada fila es un terreno (lote) y cada columna una vivienda industrializada tipo (VIT), un diseño de casa ya aprobado por el Minvu.",
        "Cada casilla dice si esa casa cabe en ese terreno con dos reglas: la norma general (plan regulador y OGUC: "
        "antejardín, distanciamiento a los vecinos, rasante, ocupación de suelo, constructibilidad, densidad bruta) "
        "y la densificación predial del art. 6.2.9.",
        "Haz clic en una casilla para ver el terreno desde arriba y en 3D, por qué cabe o no (con la fuente de cada "
        "regla) y lo que habría que agregarle a la casa, como aislación según la zona térmica.",
    ]
    extra = ("" if modo == "estatico" else
             '<p class="suave">El detalle se calcula en el momento con la API del motor.</p>')
    return ('<section class="tarjeta intro" id="que-estoy-viendo" aria-labelledby="qev-t"><h2 id="qev-t">Qué estoy viendo</h2>'
            + "".join(f"<p>{glosar(x, glos)}</p>" for x in lineas) + extra + "</section>")


def generar_demo(datos: Datos, salida: str | Path | None = None, *, modo: str = "estatico",
                 base_api: str = "/api/cad") -> str:
    """HTML de la galería. En modo «estatico», con `salida`, escribe index.html y los DXF en salida/dxf/."""
    if modo not in MODOS:
        raise ValueError(f"Modo desconocido «{modo}»: use «estatico» o «api».")
    completo = modo == "estatico"
    celdas, svgs, dxfs = _celdas(datos, completo)
    glos = glosario(datos)
    datos_js = {
        "modo": modo, "base_api": base_api.rstrip("/"), "glosario": glos, "veredicto_txt": VEREDICTO_TXT,
        "titulo_condicion": TITULO_CONDICION, "celdas": celdas,
        "vits": {vid: {"nombre": v.nombre, "fabricante": v.fabricante, "ficticio": v.ficticio}
                 for vid, v in sorted(datos.vits().items())},
        "lotes": {lid: {"nombre": lo.nombre, "comuna": lo.comuna, "zona": lo.zona, "ficticio": lo.ficticio}
                  for lid, lo in sorted(datos.lotes().items())},
    }
    plantillas = "".join(
        f'<template id="svg__{_e(clave)}__{vista}">{svg}</template>\n'
        for clave, por_vista in sorted(svgs.items()) for vista, svg in sorted(por_vista.items())
    )
    enlace_match = _e(f"{base_api.rstrip('/')}/match" if modo == "api" else "match.html")
    pagina = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>VIT en el lote · galería · Brickies by NextBrick</title>
<link rel="icon" href="data:,">
<style>{CSS}</style>
</head>
<body>
<main>
<header><h1>VIT en el lote</h1>
<p class="suave">¿Cabe esta vivienda industrializada en este terreno? Galería del motor de Brickies (Hack CChC 2026).</p>
<p class="suave"><a href="{enlace_match}">¿En qué lote cabe esta casa? (match casa ↔ lote, mover la casa y abrir en AutoCAD)</a></p></header>
{_intro(glos, modo)}
{_leyenda(datos, celdas, glos)}
{_matriz(datos, celdas)}
{_DETALLE}
{_glosario_html(glos)}
<footer class="suave"><p>El veredicto es una ayuda para decidir, no un permiso: la Dirección de Obras Municipales tiene la última palabra.</p></footer>
</main>
<script type="application/json" id="nb-datos">{_json_script(datos_js)}</script>
{plantillas}<script>{CLIENTE_AUTOCAD_JS}</script>
<script>{JS}</script>
</body>
</html>
"""
    if salida is not None:
        carpeta = Path(salida)
        carpeta.mkdir(parents=True, exist_ok=True)
        (carpeta / "index.html").write_text(pagina, encoding="utf-8")
        if dxfs:
            (carpeta / "dxf").mkdir(exist_ok=True)
            for nombre, contenido in sorted(dxfs.items()):
                (carpeta / "dxf" / nombre).write_bytes(contenido)
    return pagina
