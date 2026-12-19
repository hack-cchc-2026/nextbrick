"""Lo que se dibuja en vivo en AutoCAD: la escena del DXF del motor más un panel que se lee de lejos.

La planta, los cortes, las cotas, las capas y los colores son exactamente los de
`nextbrick_cad.dxf.exportar_dxf`: se toma ese documento y cada entidad se traduce a `entmake`
(ver entmake.py). Lo único que se reemplaza es el bloque de notas: en el DXF es un MTEXT del ancho
del dibujo con letra de 0,4 m y todas las fuentes, que con zoom extensión no se lee. En vivo va un
panel a la derecha del dibujo, con el veredicto grande, cada chequeo con su estado y su frase, y la
fuente de lo que no cumple; su letra se calcula del tamaño del dibujo (≈ 1/65 del lado mayor), así
que con zoom extensión se lee igual en un lote de 14 m o de 50 m.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from ezdxf import bbox
from nextbrick_cad.dxf import APPID, CAPAS, COLOR_ESTADO, ESTADO_TXT, exportar_dxf
from nextbrick_cad.escena import VEREDICTO_TXT, Escena, construir
from nextbrick_cad.formato import num_es
from nextbrick_cad.motor import Evaluacion
from nextbrick_cad.verificar import REGIMEN_TXT, frase_comparacion

import entmake as E

CAPA_HUELLA, CAPA_NOTA = "NB-HUELLA", "NB-NOTA"
ETIQUETA_VIVIENDA = "vivienda"  # lo que nextbrick.lsp agrupa para moverlo de una vez
# color del veredicto en el panel (ACI); «cabe» en verde para que se lea sobre fondo oscuro
COLOR_VEREDICTO = {"cabe": 3, "cabe_con_complementos": 30, "cabe_sujeto_a_confirmacion": 40, "no_cabe": 1,
                   "faltan_datos": 8}
ORDEN_ESTADO = {"no_cumple": 0, "por_confirmar": 1, "requiere_complemento": 2, "sin_dato": 3, "cumple": 4}
REGIMEN_CORTO = {"general": "general", "art_6_2_9": "art. 6.2.9"}
TITULO_CONDICION = {
    "uso_residencial": "Uso residencial", "superficie_min": "Tamaño del predio",
    "unidades_por_superficie": "Viviendas según el tamaño del predio", "patio_min": "Patio",
    "beneficiarios": "Beneficiarios", "financiamiento": "Financiamiento", "predio_elegible": "Predio elegible",
}
ALTO_RELATIVO = 1 / 65  # alto de letra del panel / lado mayor del dibujo
ANCHO_PANEL = 42  # ancho del panel en altos de letra (≈ 75 caracteres por línea)


@dataclass
class Dibujo:
    programa: str
    info: dict[str, Any]
    entidades: int
    lineas: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- panel


def _mt(s: object) -> str:
    """Texto plano seguro dentro de un MTEXT (escapa los códigos de formato)."""
    t = str(s).replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")
    return t.replace("\r\n", "\n").replace("\n", " ")


class _Panel:
    """Párrafos de un MTEXT con su escala y color; estima el alto para ubicarlo."""

    def __init__(self) -> None:
        self.parrafos: list[tuple[str, float, str]] = []  # (formato, escala, texto plano)

    def p(self, texto: str, escala: float = 1.0, color: int | None = None, *, crudo: str | None = None) -> None:
        cuerpo = crudo if crudo is not None else _mt(texto)
        fmt = "{" + (f"\\H{escala:g}x;" if escala != 1.0 else "") + (f"\\C{color};" if color is not None else "") + cuerpo + "}"
        self.parrafos.append((fmt, escala, texto))

    def blanco(self, escala: float = 0.5) -> None:
        self.parrafos.append(("{" + f"\\H{escala:g}x;" + " }", escala, " "))

    def contenido(self) -> str:
        return "\\P".join(f for f, _, _ in self.parrafos)

    def alto(self, h: float, ancho: float) -> float:
        """Alto aproximado: ~0,55·h por letra de ancho y 5/3·h por línea (interlineado de MTEXT)."""
        total = 0.0
        for _, esc, txt in self.parrafos:
            lineas = max(1, math.ceil(len(txt) * 0.55 * esc * h / ancho))
            total += lineas * esc * h * 5 / 3
        return total


def _estado(c: dict[str, Any]) -> str:
    return str(c.get("estado") or "sin_dato")


def _fuente(c: dict[str, Any]) -> str | None:
    f = c.get("fuente")
    return (f.get("texto") if isinstance(f, dict) else str(f)) if f else None


def _linea_chequeo(panel: _Panel, titulo: str, c: dict[str, Any], escala: float, con_fuente: bool) -> None:
    est = _estado(c)
    etiqueta = ESTADO_TXT.get(est, est.replace("_", " "))
    frase = c.get("frase") or ""
    plano = f"[{etiqueta}] {titulo}: {frase}"
    crudo = "{\\C%d;[%s]} %s" % (COLOR_ESTADO.get(est, 7), _mt(etiqueta), _mt(f"{titulo}: {frase}" if frase else titulo))
    panel.p(plano, escala, crudo=crudo)
    if con_fuente and _fuente(c):
        panel.p(f"Fuente: {_fuente(c)}", escala * 0.7, 8)


def construir_panel(esc: Escena, otro: Evaluacion | None = None,
                    comparacion: str | None = None) -> tuple[_Panel, _Panel]:
    """Dos textos: el principal (a la derecha: veredicto y lo que hay que mirar) y el detalle (bajo el
    dibujo: lo que cumple y las notas). Así el conjunto queda apaisado, como la pantalla."""
    pn, dt = _Panel(), _Panel()
    pn.p("NEXTBRICK · VIT EN EL LOTE · verificado en vivo por el motor", 0.7, 8)
    pn.p(esc.titulo, 1.35)
    if esc.subtitulo:
        pn.p(esc.subtitulo, 0.8, 8)
    pn.p(f"Régimen: {esc.regimen_txt}", 0.9)
    pn.p(VEREDICTO_TXT.get(esc.veredicto, esc.veredicto).upper(), 2.4, COLOR_VEREDICTO.get(esc.veredicto, 7))
    if otro is not None:
        pn.p(f"Con {REGIMEN_TXT.get(otro.regimen, otro.regimen).lower()}: "
             f"{VEREDICTO_TXT.get(otro.veredicto, otro.veredicto).lower()} (comando NBREGIMEN para verlo).", 0.85,
             COLOR_VEREDICTO.get(otro.veredicto, 7))
    if comparacion:
        pn.p(comparacion, 0.75, 8)
    pn.blanco()

    chequeos = sorted(esc.chequeos, key=lambda c: ORDEN_ESTADO.get(_estado(c), 5))
    condiciones = [{**c, "titulo": TITULO_CONDICION.get(c["id"], str(c["id"]).replace("_", " ").capitalize())}
                   for c in (esc.condiciones or [])]
    malos = [c for c in chequeos if _estado(c) != "cumple"]
    malas_cond = sorted((c for c in condiciones if _estado(c) != "cumple"), key=lambda c: ORDEN_ESTADO.get(_estado(c), 5))
    if malos or malas_cond:
        pn.p("Lo que hay que mirar", 1.1)
        for c in malos:
            _linea_chequeo(pn, c.get("titulo") or c.get("id"), c, 1.0, con_fuente=True)
        for c in malas_cond:
            _linea_chequeo(pn, f"{c['titulo']} (art. 6.2.9)", c, 1.0, con_fuente=False)
        pn.blanco()
    else:
        pn.p("Cumple todo lo que el motor revisa (el detalle, bajo el dibujo).", 0.9, 3)
    fichas = (esc.resultado or {}).get("fichas") or []
    if fichas:
        pn.p("Lo que este lote le agrega a la VIT", 1.1)
        for f in fichas:
            costo = "sin precio histórico todavía" if f.get("costo_minimo_uf") is None else f"desde {num_es(f['costo_minimo_uf'], 1)} UF"
            pn.p(f"{f.get('titulo') or f.get('id')}: {costo}.", 0.9, 30)
    pn.p("Comandos: NBVERIFICA (después de mover la casa) · NBMEJOR · NBREGIMEN · NBLOTE · NBVIT · NBAYUDA.", 0.6, 8)

    buenos = [c for c in chequeos if _estado(c) == "cumple"]
    buenas_cond = [c for c in condiciones if _estado(c) == "cumple"]
    if buenos or buenas_cond:
        dt.p("Lo que cumple", 1.0)
        for c in buenos:
            _linea_chequeo(dt, c.get("titulo") or c.get("id"), c, 0.75, con_fuente=False)
        for c in buenas_cond:
            _linea_chequeo(dt, f"{c['titulo']} (art. 6.2.9)", c, 0.75, con_fuente=False)
        dt.blanco()
    if esc.notas:
        dt.p("Notas", 0.75, 8)
        for n in esc.notas:
            dt.p(f"· {n}", 0.6, 8)
    dt.p("Dibujo 1:1 en metros, norte arriba. Las fuentes de cada regla van en el DXF y el SVG del motor.", 0.6, 8)
    return pn, dt


def _mtext(x: float, y: float, h: float, ancho: float, contenido: str) -> list[tuple[int, Any]]:
    trozos = E.trozos(contenido)
    return [
        (0, "MTEXT"), (100, "AcDbEntity"), (8, CAPA_NOTA), (62, 7), (100, "AcDbMText"),
        (10, (x, y, 0.0)), (40, h), (41, ancho), (71, 1), (72, 1),
        *[(3, t) for t in trozos[:-1]], (1, trozos[-1]),
        (7, "NB-TEXTO"), (73, 1), (44, 1.0),
    ]


# --------------------------------------------------------------------------- dibujo


def _es_notas(e: Any) -> bool:
    return e.dxftype() == "MTEXT" and e.dxf.layer.upper() == CAPA_NOTA


def caja(entidades: list[Any]) -> tuple[float, float, float, float]:
    b = bbox.extents(entidades, fast=True)
    if not b.has_data:
        return (0.0, 0.0, 10.0, 10.0)
    return (b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y)


def lineas_veredicto(ev: Evaluacion, otro: Evaluacion | None = None, avisos: list[str] | None = None) -> list[str]:
    """Lo que se imprime en la línea de comandos: el veredicto en una línea y lo que falla debajo."""
    v = ev.verificacion
    malos = [c for c in v.chequeos if c.estado == "no_cumple"]
    txt = VEREDICTO_TXT.get(ev.veredicto, ev.veredicto).upper()
    primera = f"NextBrick [{REGIMEN_CORTO.get(ev.regimen, ev.regimen)}] {v.lote.nombre or v.lote.id}: {txt}"
    if malos:
        primera += " · falla: " + ", ".join(c.titulo.split(" (")[0].lower() for c in malos)
    out = [primera]
    for c in malos:
        out.append(f"  [no cumple] {c.titulo}: {c.frase}")
    dudas = [c for c in [*v.chequeos, *v.condiciones] if c.estado == "por_confirmar"]
    if dudas:
        out.append(f"  {len(dudas)} punto(s) por confirmar con la Dirección de Obras (ver el panel).")
    if otro is not None:
        out.append(f"  Con {REGIMEN_CORTO.get(otro.regimen, otro.regimen)}: "
                   f"{VEREDICTO_TXT.get(otro.veredicto, otro.veredicto).lower()} (NBREGIMEN para cambiar).")
    for a in avisos or []:
        out.append(f"  aviso: {a}")
    return out


def dibujo_vivo(ev: Evaluacion, *, id_: str, accion: str, otro: Evaluacion | None = None,
                avisos: list[str] | None = None, extra: dict[str, Any] | None = None) -> Dibujo:
    """Programa AutoLISP que dibuja `ev` (un régimen) en el dibujo abierto."""
    esc = construir(ev)
    doc = exportar_dxf(esc)
    msp = doc.modelspace()
    entidades = [e for e in msp if not _es_notas(e)]

    # panel a la derecha del dibujo, arriba
    x0, y0, x1, y1 = caja(entidades)
    h = min(5.0, max(0.25, max(x1 - x0, y1 - y0) * ALTO_RELATIVO))
    ancho = ANCHO_PANEL * h
    comparacion = None
    if otro is not None:
        g, a = (ev, otro) if ev.regimen == "general" else (otro, ev)
        comparacion = frase_comparacion(g.verificacion, a.verificacion)
    panel, detalle = construir_panel(esc, otro, comparacion)
    px, py = x1 + 3 * h, y1                                # principal: a la derecha, arriba
    ancho_det = max(x1 - x0, 30 * h)
    dx, dy = x0, y0 - 2 * h                                # detalle: bajo el dibujo

    # lo que ocupará todo (dibujo + textos), con un margen: AutoCAD encuadra esto ANTES de dibujar,
    # para que después no haya más comandos y un solo U deshaga el comando NextBrick entero
    zx0, zx1, zy1 = x0, max(px + ancho, dx + ancho_det), y1
    zy0 = min(py - panel.alto(h, ancho), dy - detalle.alto(h, ancho_det))
    m = 0.04 * max(zx1 - zx0, y1 - zy0)
    zona = (zx0 - m, zy0 - m, zx1 + m, zy1 + m)

    prog = E.Programa(id_, f"{accion} · {ev.verificacion.vit.id} en {ev.verificacion.lote.id} · {ev.regimen}")
    prog.inicio(zona)
    E.tablas_de(doc, prog, CAPAS)
    for e in entidades:
        etiqueta = ETIQUETA_VIVIENDA if e.dxf.layer.upper() == CAPA_HUELLA else None
        alt = E.alternativa_cota(e) if e.dxftype() == "DIMENSION" else None
        prog.entidad(E.pares_entidad(e, xdata_de=(APPID,)), etiqueta, alt)  # la huella lleva la marca de orden
    prog.entidad(_mtext(px, py, h, ancho, panel.contenido()))
    prog.entidad(_mtext(dx, dy, h, ancho_det, detalle.contenido()))

    v = ev.verificacion
    lineas = lineas_veredicto(ev, otro, avisos)
    info: dict[str, Any] = {
        "id": id_, "accion": accion, "vit": v.vit.id, "lote": v.lote.id, "regimen": ev.regimen,
        "frente": int(v.lote.frente_arista), "nv": len(v.vit.huella), "veredicto": ev.veredicto,
        "veredicto_txt": VEREDICTO_TXT.get(ev.veredicto, ev.veredicto),
        "otro_regimen": otro.regimen if otro is not None else None,
        "otro_veredicto": otro.veredicto if otro is not None else None,
        "alto_texto": round(h, 3), "zona": [round(z, 3) for z in zona], "entidades": prog.entidades,
        "lineas": lineas,
    }
    if extra:
        info.update(extra)
    prog.fin(info)
    return Dibujo(prog.texto(), info, prog.entidades, lineas)
