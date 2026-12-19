"""NBDEMO: la demo guiada dentro de AutoCAD, escena por escena (lo que contesta el puente).

El presentador escribe NBDEMO y avanza con Enter. Por cada escena nextbrick.lsp le pide al puente la
acción `demo` con el número de escena (y de fase) y lo que hay dibujado; el puente arma la escena con el
motor (nada está escrito a mano: las cifras y veredictos de los textos salen de la evaluación) y la
devuelve dibujada, con una franja arriba de la lámina (capa NB-DEMO) que dice «escena N de M» y qué
mirar, y una línea para la línea de comandos.

La lista de escenas es `ESCENAS`: cambiar el orden, quitar una o cambiar un lote es editar esa lista. Una
escena cuya VIT o lote no existe en los datos se salta con un aviso. Tipos:

    dibujar       el motor pone la casa (más un corrimiento dx, dy en metros, si se pide) y la verifica
    mejor         como NBMEJOR: la mejor posición, diciendo cuánto se movió desde la dibujada
    hazlo         fase 1: invita a mover la casa con NBMUEVE (teclado o un clic); fase 2: la muestra donde quedó
    regimen       la casa donde está, verificada con otro régimen (como NBREGIMEN)
    alternativas  fase 1: miniaturas de la misma casa en todos los lotes, ordenadas (comparar);
                  fase 2: abre a tamaño completo la mejor que todavía no se ha visto
    detalle       enciende NB-DETALLE: cada chequeo con su fuente; la franja dice lo que el motor no revisa

Las plantillas de texto usan campos que llena el motor: {vit} {lugar} {lugar_corto} {origen} {veredicto}
{motivo} {falla} {fallas} {desplazamiento} {movida} {dudas} {n_lotes} {conteo} {mejor_lugar}
{no_revisado} {n_no_revisado}. {veredicto} sale en el color del veredicto.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import ezdxf
from ezdxf.enums import MTextEntityAlignment, TextEntityAlignment
from nextbrick_cad import servicios as S
from nextbrick_cad.datos import ErrorDatos
from nextbrick_cad.dxf import COLOR_VEREDICTO, ESTILO_TEXTO, VAR_ESCALA, ancho_texto, envolver, linea_corta
from nextbrick_cad.escena import VEREDICTO_TXT
from nextbrick_cad.formato import m as fm
from nextbrick_cad.formato import num_es
from nextbrick_cad.motor import Evaluacion, evaluar
from nextbrick_cad.emplazar import Posicion
from nextbrick_cad.verificar import NO_REVISADO, origen_lote

import entmake as E

if TYPE_CHECKING:
    from puente import Puente, Respuesta

CAPA_DEMO = "NB-DEMO"
COLOR_DEMO = 30  # naranja: se lee sobre el fondo oscuro y en papel
CAPAS_DEMO = {CAPA_DEMO: (COLOR_DEMO, 25, "NBDEMO: franja de la escena y miniaturas (se borra al terminar)")}
CABEN = ("cabe", "cabe_con_complementos", "cabe_sujeto_a_confirmacion")
PAUSA_ENTER, PAUSA_MOVER = "enter", "mover"
FICHA_CORTA = {"termico": "térmico", "fundacion": "fundación", "sanitario": "sanitario"}
VIT = "baumax-pequeno-condominio-3p"


@dataclass(frozen=True)
class Escena:
    id: str
    tipo: str
    titulo: str  # para la Terminal y los avisos
    franja: str  # texto de la franja (plantilla)
    linea: str  # la línea de comandos (plantilla): qué mirar
    vit: str | None = None
    lote: str | None = None
    regimen: str = "general"
    dx: float = 0.0
    dy: float = 0.0
    franja2: str = ""  # fase 2 (hazlo, alternativas)
    linea2: str = ""


ESCENAS: list[Escena] = [
    Escena("centrada", "dibujar", "La casa tipo en El Quisco",
           "{vit} en {lugar} ({origen}). El motor la ubica y la verifica: {veredicto} · {motivo}",
           "Mire el cuadro de rótulos, a la derecha: {veredicto}, {motivo}.",
           VIT, "el-quisco-01"),
    Escena("corrida", "dibujar", "La casa corrida hacia el vecino",
           "La misma casa, corrida {desplazamiento}: {veredicto} · {fallas}",
           "{veredicto}. Mire lo rojo: {falla}.",
           VIT, "el-quisco-01", dx=-4.0),
    Escena("mejor", "mejor", "NBMEJOR la devuelve",
           "NBMEJOR: el motor busca la posición que cumple y deja la casa ahí ({movida}): {veredicto} · {motivo}",
           "El motor la {movida}: {veredicto}.",
           VIT, "el-quisco-01"),
    Escena("hazlo", "hazlo", "Hazlo tú",
           "Hazlo tú: I izquierda, D derecha, F fondo, C calle (y Enter), G gira, L un clic; el motor verifica "
           "cada paso. A sigue · S sale",
           "Hazlo tú: I, D, F o C y Enter mueve la casa (izquierda, derecha, fondo, calle), G la gira, L con un "
           "clic; el motor la verifica en cada paso. A (o Enter sin moverla) sigue · S sale.",
           VIT, "el-quisco-01",
           franja2="Donde usted la dejó: {veredicto} · {motivo}",
           linea2="Donde la dejó: {veredicto}, {falla}."),
    Escena("otro-lote", "dibujar", "La misma casa en otro lote",
           "La misma casa en otro lote: {lugar} ({origen}), norma general: {veredicto} · {fallas}",
           "Otro lote, con la norma general: {veredicto}. Mire lo rojo: {falla}.",
           VIT, "lo-barnechea-02"),
    Escena("regimen", "regimen", "El mismo lugar con el art. 6.2.9",
           "La casa en el mismo lugar, con densificación predial (OGUC art. 6.2.9): {veredicto} · {motivo}",
           "Con el art. 6.2.9: {veredicto}; {motivo} (cuadro de rótulos).",
           VIT, "lo-barnechea-02", "art_6_2_9"),
    Escena("alternativas", "alternativas", "¿Dónde más cabe?",
           "¿Dónde más cabe? {vit} en los {n_lotes} lotes, con la norma general: {conteo}",
           "Verde: cabe. Enter abre la mejor que aún no vimos: {mejor_lugar}.",
           VIT, None, "general",
           franja2="La mejor alternativa que aún no vimos: {lugar} ({origen}): {veredicto} · {motivo}",
           linea2="{lugar_corto}: {veredicto}, {motivo}."),
    Escena("osm", "dibujar", "Un sitio real de OpenStreetMap",
           "Un {origen} ({lugar}) con otra VIT, {vit}: {veredicto} · {fallas}",
           "Sitio real, otra casa: {veredicto}. Mire lo rojo: {falla}.",
           "baumax-edificio-5p", "lo-barnechea-04"),
    Escena("detalle", "detalle", "El detalle y lo que no revisa",
           "A la derecha, cada chequeo con su fuente (NBDETALLE). El motor NO revisa: {no_revisado}.",
           "A la derecha, cada chequeo con su fuente; arriba, lo que el motor no revisa ({n_no_revisado} temas).",
           "baumax-edificio-5p", "lo-barnechea-04"),
]
FASES = {"hazlo": 2, "alternativas": 2}


# --------------------------------------------------------------------------- textos


def _primera_minuscula(s: str) -> str:
    return s[:1].lower() + s[1:] if s[:2] != s[:2].upper() else s


def lugar(lote: Any) -> str:
    """El nombre del lote sin el paréntesis final («(OSM)», «(aquí cabe)»): el origen se dice aparte."""
    return re.sub(r"\s*\([^()]*\)\s*$", "", lote.nombre or lote.id)


def lugar_corto(lote: Any) -> str:
    return f"{lote.comuna} ({lote.zona})" if lote.comuna and lote.zona else lugar(lote)


def origen(lote: Any) -> str:
    """De dónde sale el lote, sin llamar real a uno de ejemplo."""
    o = origen_lote(lote)
    return {"ficticio": "lote de ejemplo, ficticio", "real_osm": "sitio mapeado en OpenStreetMap"}.get(
        o["tipo"], "sitio de un conjunto completo, no un lote individual")


def es_esquina(lote: Any) -> bool:
    return len(getattr(lote, "frentes_aristas", ()) or ()) > 1


def _veredicto(v: str) -> str:
    return VEREDICTO_TXT.get(v, v).upper()


def _todos(ev: Evaluacion) -> list[dict[str, Any]]:
    v = ev.verificacion
    return [c.a_dict() for c in [*v.chequeos, *v.condiciones]]


def _fallas(ev: Evaluacion, n: int) -> list[str]:
    return [_primera_minuscula(linea_corta(c)) for c in _todos(ev) if c["estado"] == "no_cumple"][:n]


def _dudas(ev: Evaluacion) -> int:
    return sum(1 for c in _todos(ev) if c["estado"] == "por_confirmar")


def motivo(ev: Evaluacion) -> str:
    """Por qué ese veredicto, en pocas palabras y con las cifras del motor."""
    v = ev.verificacion
    if ev.veredicto == "no_cabe":
        return " · ".join(_fallas(ev, 2)) or "falla un chequeo"
    if ev.veredicto == "cabe_sujeto_a_confirmacion":
        n = _dudas(ev)
        return f"{n} punto{'s' if n != 1 else ''} por confirmar con la Dirección de Obras"
    if ev.veredicto == "cabe_con_complementos":
        fichas = [f for f in ev.complementos["fichas"] if f.get("gatillo") != "opcional"]
        nombres = [FICHA_CORTA.get(f.get("id"), f.get("id")) for f in fichas]
        return f"necesita complemento {', '.join(nombres)}" if nombres else "necesita complementos"
    if ev.veredicto == "faltan_datos":
        sin = [c.titulo.split(" (")[0].lower() for c in v.chequeos if c.estado == "sin_dato" and c.grupo == "plan_regulador"]
        return "el plan regulador no informa " + ", ".join(sin) if sin else "faltan datos del plan regulador"
    d = next((c for c in v.chequeos if c.id == "distanciamientos"), None)
    if d is not None and isinstance(d.valor, (int, float)) and isinstance(d.limite, (int, float)):
        return f"a {fm(float(d.valor))} del vecino más cercano (mín. {fm(float(d.limite))})"
    buenos = sum(1 for c in v.chequeos if c.estado == "cumple")
    return f"{buenos} chequeos cumplen"


def _desplazamiento(dx: float, dy: float) -> str:
    partes = []
    if abs(dx) > 1e-9:
        partes.append(f"{fm(abs(dx))} a la {'izquierda' if dx < 0 else 'derecha'}")
    if abs(dy) > 1e-9:
        partes.append(f"{fm(abs(dy))} hacia {'abajo' if dy < 0 else 'arriba'}")
    return " y ".join(partes) or "a mano"


def contexto(ev: Evaluacion | None, esc: Escena, **extra: str) -> dict[str, str]:
    """Los campos de las plantillas, con los datos y el resultado del motor."""
    no_rev = [x.get("corto") or x["id"] for x in NO_REVISADO]
    ctx: dict[str, str] = {"desplazamiento": _desplazamiento(esc.dx, esc.dy), "no_revisado": ", ".join(no_rev),
                           "n_no_revisado": str(len(no_rev))}
    if ev is not None:
        v = ev.verificacion
        f = _fallas(ev, 2)
        mot = motivo(ev)
        n = _dudas(ev)
        ctx.update(vit=v.vit.nombre or v.vit.id, lugar=lugar(v.lote), lugar_corto=lugar_corto(v.lote),
                   origen=origen(v.lote), veredicto=_veredicto(ev.veredicto), motivo=mot,
                   falla=f[0] if f else mot, fallas=" · ".join(f) if f else mot,
                   dudas=f"{n} punto{'s' if n != 1 else ''} por confirmar")
    ctx.update(extra)
    return ctx


def segmentos(plantilla: str, ctx: dict[str, str], color: int | None) -> list[tuple[str, int | None]]:
    """La plantilla llena, en trozos (texto, color): {veredicto} va en su color."""
    partes = plantilla.split("{veredicto}")
    out: list[tuple[str, int | None]] = []
    for i, p in enumerate(partes):
        if p:
            out.append((p.format_map(ctx), None))
        if i < len(partes) - 1:
            out.append((ctx["veredicto"], color))
    return out


def _plano(segs: list[tuple[str, int | None]]) -> str:
    return "".join(t for t, _ in segs)


def _mtexto(s: str) -> str:
    return s.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}").replace("\n", " ")


# --------------------------------------------------------------------------- dibujo de la franja


def _texto(msp: Any, txt: str, p: tuple[float, float], h: float, color: int, alin: TextEntityAlignment) -> None:
    t = msp.add_text(txt, height=h, dxfattribs={"layer": CAPA_DEMO, "color": color, "style": ESTILO_TEXTO})
    t.set_placement(p, align=alin)


def _ajustado(txt: str, h: float, ancho: float) -> float:
    """Alto de letra para que `txt` quepa en `ancho` (nunca más que `h`)."""
    w = ancho_texto(txt, h)
    return h if w <= ancho else h * ancho / w


def _rect(msp: Any, x0: float, y0: float, x1: float, y1: float, color: int, grosor: int) -> None:
    msp.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], format="xy", close=True,
                       dxfattribs={"layer": CAPA_DEMO, "color": color, "lineweight": grosor})


def _relleno(msp: Any, pts: list[tuple[float, float]], color: int) -> None:
    h = msp.add_hatch(color=color, dxfattribs={"layer": CAPA_DEMO})
    h.set_solid_fill(color=color, style=0)
    h.paths.add_polyline_path(pts, is_closed=True)


def dibujar_franja(msp: Any, caja: tuple[float, float, float, float], k: float, n: int, total: int,
                   segs: list[tuple[str, int | None]], acento: int) -> tuple[float, float, float, float]:
    """La franja de la escena sobre la lámina (no la pisa): «DEMO · ESCENA N DE M» y el texto. `k`: metros por mm
    de lámina. Devuelve lo que ocupa."""
    x0, _, x1, y1 = caja
    mm = lambda v: v * k  # noqa: E731
    pad, barra = mm(3.5), mm(2.5)
    h1, h2 = mm(2.6), mm(5.0)
    xt = x0 + barra + pad
    ancho = (x1 - pad) - xt
    plano = _plano(segs)
    renglones = len(envolver(plano, h2, ancho))
    alto = pad + h1 * 1.4 + mm(2.2) + renglones * h2 * 5 / 3 + pad * 0.7
    yb = y1 + mm(5.0)
    yt = yb + alto
    _rect(msp, x0, yb, x1, yt, COLOR_DEMO, 35)
    _relleno(msp, [(x0, yb), (x0 + barra, yb), (x0 + barra, yt), (x0, yt)], acento)
    _texto(msp, f"DEMO NEXTBRICK · ESCENA {n} DE {total}", (xt, yt - pad - h1), h1, COLOR_DEMO, TextEntityAlignment.LEFT)
    ayuda = "Enter: seguir · un número: ir a esa escena · S o Esc: salir"
    _texto(msp, ayuda, (x1 - pad, yt - pad - h1), _ajustado(ayuda, h1 * 0.9, ancho * 0.45), 8, TextEntityAlignment.RIGHT)
    texto = "".join(_mtexto(t) if c is None else "{\\C%d;%s}" % (c, _mtexto(t)) for t, c in segs)
    mt = msp.add_mtext(texto, dxfattribs={"layer": CAPA_DEMO, "color": 7, "style": ESTILO_TEXTO, "char_height": h2,
                                          "width": ancho})
    mt.set_location((xt, yt - pad - h1 * 1.4 - mm(2.2)), attachment_point=MTextEntityAlignment.TOP_LEFT)
    return (x0, yb, x1, yt)


def pie(n: int, total: int, fase: int, fases: int) -> str:
    """El final de la línea de cada escena: qué hace Enter y cómo salir, siempre a la vista. Los números de
    escena se mencionan solo en la primera (y si el presentador escribe algo que no se entiende)."""
    if n == total and fase == fases:
        return "Enter (o S) termina: "
    if n == 1 and fase == 1:
        return "Enter sigue · un número va a esa escena · S sale: "
    return "Enter sigue · S sale: "


def franja(n: int, total: int, segs: list[tuple[str, int | None]], acento: int):
    """El adorno para vivo.dibujo_vivo: la franja arriba de la lámina, a la escala de la lámina."""
    def decorar(doc: Any, caja: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
        cv = doc.header.custom_vars
        escala = int(cv.get(VAR_ESCALA)) if cv.has_tag(VAR_ESCALA) else 250
        return dibujar_franja(doc.modelspace(), caja, escala / 1000.0, n, total, segs, acento)
    return decorar


# --------------------------------------------------------------------------- miniaturas: ¿dónde más cabe?

COLUMNAS, ANCHO_MM, ALTO_MM, HUECO_MM, CABEZA_MM = 6, 56.0, 76.0, 4.0, 16.0


def _barra(largo_m: float) -> float:
    for b in (1, 2, 5, 10, 20, 50, 100, 200, 500):
        if b >= largo_m * 0.25:
            return float(b)
    return 1000.0


def _por_que(ev: Evaluacion) -> str:
    v = ev.verificacion
    if ev.veredicto == "no_cabe":
        tits = [c.titulo.split(" (")[0].lower() for c in [*v.chequeos, *v.condiciones] if c.estado == "no_cumple"]
        return "falla: " + ", ".join(dict.fromkeys(tits))
    return motivo(ev)


def alternativas(pu: "Puente", vit: str, regimen: str, vistos: set[str]) -> tuple[dict[str, Any], list[Evaluacion], str | None]:
    """El ranking del motor (comparar) para la VIT, la evaluación de cada lote y la mejor que no se ha visto."""
    res = S.comparar_lotes(pu.datos, vit, regimen=regimen)
    evs = []
    for f in res["filas"]:
        ev = evaluar(pu.datos, vit, f["lote"], regimen=regimen)
        assert isinstance(ev, Evaluacion)
        evs.append(ev)
    mejor = next((f["lote"] for f in res["filas"] if f["veredicto"] in CABEN and f["lote"] not in vistos), None)
    return res, evs, mejor


def hoja_alternativas(res: dict[str, Any], evs: list[Evaluacion], mejor: str | None, actual: str | None,
                      ancla: tuple[float, float], k: float) -> ezdxf.document.Drawing:
    """Una hoja de miniaturas (capa NB-DEMO): cada lote con la casa donde la pone el motor, en el color de su
    veredicto, ordenados como en comparar. `ancla`: esquina superior izquierda; `k`: metros por mm de lámina."""
    doc = ezdxf.new("R2010", setup=False, units=6)
    doc.styles.new(ESTILO_TEXTO, dxfattribs={"font": "arial.ttf"})
    doc.layers.add(CAPA_DEMO, color=COLOR_DEMO, lineweight=25)
    msp = doc.modelspace()
    mm = lambda v: v * k  # noqa: E731
    ax, ay = ancla
    filas = max(1, math.ceil(len(evs) / COLUMNAS))
    ancho_total = COLUMNAS * ANCHO_MM + (COLUMNAS - 1) * HUECO_MM
    alto_total = CABEZA_MM + filas * ALTO_MM + (filas - 1) * HUECO_MM
    _rect(msp, ax - mm(4), ay - mm(alto_total + 4), ax + mm(ancho_total + 4), ay + mm(2), COLOR_DEMO, 35)
    reg = "norma general" if res.get("regimen") == "general" else "densificación predial (art. 6.2.9)"
    titulo = f"¿DÓNDE MÁS CABE? · {evs[0].verificacion.vit.nombre if evs else res['vit']} · {len(evs)} lotes · {reg}"
    _texto(msp, titulo, (ax, ay - mm(6.0)), mm(_ajustado(titulo, 4.4, ancho_total)), 7, TextEntityAlignment.LEFT)
    sub = ("Ordenados por veredicto y puntaje (comparar). La casa va donde la pone el motor; cada miniatura "
           "tiene su propia escala (ver su barra). La calle es la línea gris doble.")
    _texto(msp, sub, (ax, ay - mm(11.5)), mm(_ajustado(sub, 2.5, ancho_total)), 8, TextEntityAlignment.LEFT)
    for i, (f, ev) in enumerate(zip(res["filas"], evs)):
        col, fila = i % COLUMNAS, i // COLUMNAS
        cx0 = ax + mm(col * (ANCHO_MM + HUECO_MM))
        cy1 = ay - mm(CABEZA_MM + fila * (ALTO_MM + HUECO_MM))
        _miniatura(msp, f, ev, cx0, cy1, k, es_mejor=f["lote"] == mejor, es_actual=f["lote"] == actual)
    return doc


def _miniatura(msp: Any, f: dict[str, Any], ev: Evaluacion, x0: float, y1: float, k: float, *, es_mejor: bool,
               es_actual: bool) -> None:
    mm = lambda v: v * k  # noqa: E731
    lote = ev.verificacion.lote
    color = COLOR_VEREDICTO.get(ev.veredicto, 7)
    x1, y0 = x0 + mm(ANCHO_MM), y1 - mm(ALTO_MM)
    _rect(msp, x0, y0, x1, y1, color, 50 if es_mejor else 25)
    if es_mejor:
        _rect(msp, x0 - mm(1.3), y0 - mm(1.3), x1 + mm(1.3), y1 + mm(1.3), COLOR_DEMO, 70)
    util = ANCHO_MM - 6.0
    cab = f"{f['posicion']}. {lugar_corto(lote)}"
    _texto(msp, cab, (x0 + mm(3), y1 - mm(6.2)), mm(_ajustado(cab, 3.4, util)), 7, TextEntityAlignment.LEFT)
    org = origen(lote) + (" · esquina" if es_esquina(lote) else "")
    _texto(msp, org, (x0 + mm(3), y1 - mm(10.4)), mm(_ajustado(org, 2.3, util)),
           42 if lote.ficticio else 150, TextEntityAlignment.LEFT)
    marca = "Enter: la abre" if es_mejor else ("estábamos aquí" if es_actual else "")
    if marca:
        _texto(msp, marca, (x1 - mm(3), y0 + mm(2.4)), mm(2.2), COLOR_DEMO, TextEntityAlignment.RIGHT)
    # el lote y la casa, a escala propia dentro de un recuadro de 50 × 32 mm
    bx0, by1, bw, bh = x0 + mm(3), y1 - mm(13), mm(util), mm(32)
    pts = [(float(x), float(y)) for x, y in lote.poligono]
    lx0, ly0 = min(p[0] for p in pts), min(p[1] for p in pts)
    lx1, ly1 = max(p[0] for p in pts), max(p[1] for p in pts)
    s = 0.92 * min(bw / max(lx1 - lx0, 1e-6), bh / max(ly1 - ly0, 1e-6))
    ox = bx0 + (bw - s * (lx1 - lx0)) / 2 - s * lx0
    oy = by1 - bh + (bh - s * (ly1 - ly0)) / 2 - s * ly0

    def t(p: tuple[float, float]) -> tuple[float, float]:
        return (ox + s * p[0], oy + s * p[1])

    msp.add_lwpolyline([t(p) for p in pts], format="xy", close=True,
                       dxfattribs={"layer": CAPA_DEMO, "color": 7, "lineweight": 35})
    cx, cy = sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts)
    for a in (lote.frentes_aristas or (lote.frente_arista,)):  # la calle: una línea doble por fuera del frente
        (px, py), (qx, qy) = t(pts[a % len(pts)]), t(pts[(a + 1) % len(pts)])
        largo = math.hypot(qx - px, qy - py) or 1.0
        nx, ny = (qy - py) / largo, -(qx - px) / largo
        mx, my = t((cx, cy))
        if (px - mx) * nx + (py - my) * ny < 0:
            nx, ny = -nx, -ny
        for d in (1.1, 2.4):
            msp.add_lwpolyline([(px + nx * mm(d), py + ny * mm(d)), (qx + nx * mm(d), qy + ny * mm(d))], format="xy",
                               dxfattribs={"layer": CAPA_DEMO, "color": 8, "lineweight": 25})
    casa = [t((float(x), float(y))) for x, y in list(ev.emplazamiento.huella.exterior.coords)[:-1]]
    _relleno(msp, casa, color)
    msp.add_lwpolyline(casa, format="xy", close=True, dxfattribs={"layer": CAPA_DEMO, "color": 7, "lineweight": 18})
    b = _barra(max(lx1 - lx0, ly1 - ly0))
    yb = by1 - bh - mm(4.6)  # debajo de la calle
    msp.add_lwpolyline([(bx0, yb), (bx0 + s * b, yb)], format="xy",
                       dxfattribs={"layer": CAPA_DEMO, "color": 7, "lineweight": 35})
    _texto(msp, f"{num_es(b, 0)} m", (bx0 + s * b + mm(1.2), yb - mm(0.8)), mm(1.9), 8, TextEntityAlignment.LEFT)
    ver = _veredicto(ev.veredicto)
    _texto(msp, ver, (x0 + mm(3), y1 - mm(56.5)), mm(_ajustado(ver, 3.3, util)), color, TextEntityAlignment.LEFT)
    for j, r in enumerate(envolver(_por_que(ev), mm(2.3), mm(util))[:3]):
        _texto(msp, r, (x0 + mm(3), y1 - mm(61.2 + j * 3.4)), mm(2.3), 7, TextEntityAlignment.LEFT)


# --------------------------------------------------------------------------- el pedido «demo»


def _entero(v: Any, defecto: int) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return defecto


def faltante(pu: "Puente", esc: Escena) -> str | None:
    """Qué falta en los datos para la escena (se salta con este aviso), o None."""
    try:
        if esc.vit:
            pu.datos.vit(esc.vit)
        if esc.lote:
            pu.datos.lote(esc.lote)
    except (KeyError, ErrorDatos) as e:
        return str(e.args[0] if e.args else e)
    return None


def _dibujado_es(pedido: dict[str, Any], vit: str | None, lote: str | None) -> bool:
    """¿Lo dibujado en AutoCAD es esa VIT en ese lote (y hay una sola casa que leer)?"""
    return bool(pedido.get("huella") and pedido.get("lote_poligono") and pedido.get("vit") == vit
                and pedido.get("lote") == lote)


def _zona(v: Any) -> tuple[float, float, float, float] | None:
    """«(x0 y0 x1 y1)» guardado por nextbrick.lsp → 4 números, o None."""
    nums = re.findall(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?", str(v or ""))
    if len(nums) != 4:
        return None
    x0, y0, x1, y1 = (float(x) for x in nums)
    return (x0, y0, x1, y1) if x1 > x0 and y1 > y0 else None


def lotes_vistos(hasta: int) -> set[str]:
    return {e.lote for e in ESCENAS[: hasta - 1] if e.lote}


def atender(pu: "Puente", pedido: dict[str, Any]) -> "Respuesta":
    """Una escena (y fase) de NBDEMO, dibujada con su franja."""
    from puente import ErrorPedido, Respuesta

    total = len(ESCENAS)
    n, fase = _entero(pedido.get("escena"), 1), _entero(pedido.get("fase"), 1)
    if not 1 <= n <= total:
        raise ErrorPedido(f"La demo tiene {total} escenas: escriba un número de 1 a {total}.")
    esc = ESCENAS[n - 1]
    fases = FASES.get(esc.tipo, 1)
    fase = min(max(fase, 1), fases)
    base = {"demo": True, "demo_n": n, "demo_total": total, "demo_fase": fase, "demo_fases": fases,
            "demo_id": esc.id, "lineas": []}
    falta = faltante(pu, esc)
    if falta:
        p = E.Programa(pedido["id"], f"demo {n} saltada")
        p.mensaje(f"Escena {n} de {total} («{esc.titulo}») se salta: {falta}")
        p.fin({**base, "demo_saltar": True})
        return Respuesta(p.texto(), {}, f"{'demo ' + str(n) + '/' + str(total):<15} se salta: {falta}")

    if esc.tipo == "alternativas" and fase == 1:
        return _hoja(pu, pedido, esc, n, total, base)

    extra_ctx: dict[str, str] = {}
    plantilla, linea = esc.franja, esc.linea
    pausa = PAUSA_ENTER
    if esc.tipo == "dibujar":
        if esc.dx or esc.dy:
            auto = evaluar(pu.datos, esc.vit, esc.lote, regimen=esc.regimen)
            assert isinstance(auto, Evaluacion)
            e = auto.emplazamiento
            pos = Posicion(e.origen[0] + esc.dx, e.origen[1] + esc.dy, e.rotacion_grados)
            ev, otro, avisos = pu.evaluar_dibujo({"vit": esc.vit, "lote": esc.lote}, esc.regimen, posicion=pos)
        else:
            ev, otro, avisos = pu.evaluar_dibujo({"vit": esc.vit, "lote": esc.lote}, esc.regimen)
    elif esc.tipo == "mejor":
        ev, otro, avisos = pu.evaluar_dibujo({"vit": esc.vit, "lote": esc.lote}, esc.regimen, mejor=True)
        if _dibujado_es(pedido, esc.vit, esc.lote):
            d = pu.distancia_movida(pedido["huella"], ev)
            extra_ctx["movida"] = "dejó donde estaba" if d < 0.01 else f"movió {fm(d)}"
        else:
            extra_ctx["movida"] = "puso donde mejor cumple"
    elif esc.tipo in ("hazlo", "detalle") or (esc.tipo == "regimen"):
        if _dibujado_es(pedido, esc.vit, esc.lote):
            ev, otro, avisos = pu.evaluar_dibujado({**pedido, "vit": esc.vit, "lote": esc.lote}, esc.regimen)
        elif esc.tipo == "regimen":  # la posición que el motor elige con la norma general, con el otro régimen
            general, _, avisos = pu.evaluar_dibujo({"vit": esc.vit, "lote": esc.lote}, "general")
            e = general.emplazamiento
            ev, otro, avisos = pu.evaluar_dibujo({"vit": esc.vit, "lote": esc.lote}, esc.regimen,
                                                 posicion=Posicion(e.origen[0], e.origen[1], e.rotacion_grados))
        else:
            ev, otro, avisos = pu.evaluar_dibujo({"vit": esc.vit, "lote": esc.lote}, esc.regimen)
        if esc.tipo == "hazlo":
            if fase == 1:
                pausa = PAUSA_MOVER
            else:
                plantilla, linea = esc.franja2, esc.linea2
    elif esc.tipo == "alternativas":  # fase 2: la mejor alternativa a tamaño completo
        _, _, mejor = alternativas(pu, esc.vit, esc.regimen, lotes_vistos(n))
        if mejor is None:
            p = E.Programa(pedido["id"], f"demo {n} sin alternativa")
            p.mensaje("No hay otro lote donde esta casa quepa que no hayamos visto: sigo con la próxima escena.")
            p.fin({**base, "demo_saltar": True})
            return Respuesta(p.texto(), {}, f"{'demo ' + str(n) + '/' + str(total):<15} sin alternativa")
        ev, otro, avisos = pu.evaluar_dibujo({"vit": esc.vit, "lote": mejor}, esc.regimen)
        plantilla, linea = esc.franja2, esc.linea2
    else:
        raise ErrorPedido(f"Escena {n}: tipo desconocido «{esc.tipo}».")

    ctx = contexto(ev, esc, **extra_ctx)
    color = COLOR_VEREDICTO.get(ev.veredicto, 7)
    segs = segmentos(plantilla, ctx, color)
    texto_linea = f"[{n}/{total}] {linea.format_map(ctx)}"
    if pausa == PAUSA_ENTER:
        texto_linea += " " + pie(n, total, fase, fases)
    extra = {**base, "demo_pausa": pausa, "demo_linea": texto_linea, "demo_franja": _plano(segs),
             "demo_detalle": esc.tipo == "detalle"}
    etiqueta = f"demo {n}/{total}" + (f" ({fase}/{fases})" if fases > 1 else "")
    r = pu.responder(ev, otro, avisos, pedido, "demo", etiqueta, decorar=franja(n, total, segs, color),
                     extra=extra, capas_extra=CAPAS_DEMO)
    return r


def _hoja(pu: "Puente", pedido: dict[str, Any], esc: Escena, n: int, total: int, base: dict[str, Any]) -> "Respuesta":
    """Fase 1 de «alternativas»: las miniaturas, a la derecha de la lámina que ya está dibujada (que no se borra)."""
    from puente import Respuesta

    res, evs, mejor = alternativas(pu, esc.vit, esc.regimen, lotes_vistos(n))
    zona = _zona(pedido.get("zona"))
    filas = max(1, math.ceil(len(evs) / COLUMNAS))
    alto_mm = CABEZA_MM + filas * ALTO_MM + (filas - 1) * HUECO_MM
    if zona:
        k = (zona[3] - zona[1]) / alto_mm  # la hoja mide lo mismo que la lámina de al lado
        ancla = (zona[2] + 0.12 * (zona[2] - zona[0]), zona[3])
    else:
        k, ancla = 0.5, (0.0, 0.0)
    doc = hoja_alternativas(res, evs, mejor, pedido.get("lote"), ancla, k)
    from ezdxf import bbox

    b = bbox.extents(doc.modelspace(), fast=True)
    caja = (b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y)
    conteo: dict[str, int] = {}
    for ev in evs:
        conteo[ev.veredicto] = conteo.get(ev.veredicto, 0) + 1
    nombres = {"cabe": ("cabe", "caben"), "cabe_con_complementos": ("cabe con complementos", "caben con complementos"),
               "cabe_sujeto_a_confirmacion": ("cabe sujeto a confirmar", "caben sujetos a confirmar"),
               "faltan_datos": ("con datos faltantes", "con datos faltantes"), "no_cabe": ("no cabe", "no caben")}
    orden = ["cabe", "cabe_con_complementos", "cabe_sujeto_a_confirmacion", "faltan_datos", "no_cabe"]
    txt_conteo = ", ".join(f"{conteo[v]} {nombres[v][0 if conteo[v] == 1 else 1]}" for v in orden if conteo.get(v))
    lote_mejor = pu.datos.lote(mejor) if mejor else None
    ctx = contexto(None, esc, vit=evs[0].verificacion.vit.nombre if evs else esc.vit or "", n_lotes=str(len(evs)),
                   conteo=txt_conteo, veredicto="",
                   mejor_lugar=f"{lugar_corto(lote_mejor)}, {origen(lote_mejor)}" if lote_mejor else "no hay otra")
    segs = [s for s in segmentos(esc.franja, ctx, None) if s[0]]
    caja_franja = dibujar_franja(doc.modelspace(), caja, k, n, total, segs, COLOR_DEMO)
    x0, y0 = min(caja[0], caja_franja[0]), min(caja[1], caja_franja[1])
    x1, y1 = max(caja[2], caja_franja[2]), max(caja[3], caja_franja[3])
    m = 0.03 * max(x1 - x0, y1 - y0)
    encuadre = [round(x0 - m, 3), round(y0 - m, 3), round(x1 + m, 3), round(y1 + m, 3)]
    p = E.Programa(pedido["id"], f"demo {n} alternativas")
    p.superponer(encuadre)
    E.tablas_de(doc, p, CAPAS_DEMO)
    for e in doc.modelspace():
        p.entidad(E.pares_entidad(e))
    linea = f"[{n}/{total}] {esc.linea.format_map(ctx)} {pie(n, total, 1, 2)}"
    p.fin({**base, "demo_pausa": PAUSA_ENTER, "demo_linea": linea, "demo_franja": _plano(segs),
           "demo_miniaturas": len(evs), "demo_mejor": mejor, "encuadre": encuadre})
    resumen = (f"{'demo ' + str(n) + '/' + str(total) + ' (1/2)':<15} ¿dónde más cabe? {len(evs)} lotes: {txt_conteo}"
               f" · mejor sin ver: {mejor or 'ninguna'}")
    return Respuesta(p.texto(), {}, resumen)
