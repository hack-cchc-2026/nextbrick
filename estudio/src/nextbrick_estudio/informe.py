"""Informe de adjudicación en PDF: el documento que firma el jefe/a de estudios.

Sale de las mismas funciones que la API y que el cuadro en Excel (`Servicio.licitacion`,
`.ranking`, `.hallazgos` y la última corrida guardada del agente): no recalcula nada ni corre
el agente. Usa fpdf2 (Python puro, sin binarios del sistema) con la fuente Helvetica que trae
la librería; cubre Latin-1, así que tildes, ñ, «» y · salen bien. Los pocos caracteres fuera
de Latin-1 (guiones largos, flechas) se reemplazan por equivalentes ASCII.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fpdf import FPDF, FontFace

from nextbrick_estudio import agente, textos
from nextbrick_estudio.exportar import (
    NOTA_MONEDA_IVA, PIE_DEMO, TIPO_DE, _ahora, _cl, _detalle, _fuente, moneda_iva_texto,
)
from nextbrick_estudio.servicio import Servicio
from nextbrick_estudio.uf import uf_respaldo

MIME_PDF = "application/pdf"
FUENTE = "Helvetica"
GRIS_TEXTO = (90, 90, 90)
GRIS_ENCABEZADO = (233, 236, 239)
ESTILO_ENCABEZADO = FontFace(emphasis="BOLD", fill_color=GRIS_ENCABEZADO)
DECISION_DE = {"pendiente": "Sin decisión", "confirmada": "Confirmado",
               "descartada": "Descartado"}
NOTA_AGENTE = ("El agente revisa las cotizaciones y recomienda; no adjudica. La adjudicación "
               "es una decisión de la persona que firma este informe.")
REEMPLAZOS = str.maketrans({"—": "-", "–": "-", "→": "->", "←": "<-", "“": '"', "”": '"',
                            "‘": "'", "’": "'", "…": "...", "≥": ">=", "≤": "<=", "•": "·",
                            })
ESPACIO_FIJO = "\u00a0"  # Latin-1: evita que «$» quede solo al final de una línea

Json = dict[str, Any]


def nombre_archivo(licitacion_id: str, criterio: str) -> str:
    return f"informe-{licitacion_id}-{criterio}.pdf"


def clp(valor: float | None) -> str:
    """Monto en pesos con punto de miles: `$ 172.815.290` (espacio que no se corta)."""
    if valor is None:
        return "s/d"
    return f"${ESPACIO_FIJO}{valor:,.0f}".replace(",", ".")


def _txt(texto: object) -> str:
    """Texto apto para la fuente Latin-1 de fpdf2."""
    limpio = str(texto).translate(REEMPLAZOS)
    return limpio.encode("latin-1", "replace").decode("latin-1")


class _Documento(FPDF):
    def __init__(self, pie_demo: bool) -> None:
        super().__init__(orientation="P", unit="mm", format="A4")
        self.pie_demo = pie_demo
        self.set_margins(15, 15, 15)
        self.set_auto_page_break(auto=True, margin=18)
        self.set_title("Informe de adjudicación")
        self.set_creator("Brickies by NextBrick")

    def footer(self) -> None:
        self.set_y(-12)
        self.set_font(FUENTE, "I", 8)
        self.set_text_color(*GRIS_TEXTO)
        izquierda = PIE_DEMO if self.pie_demo else "Brickies by NextBrick · estudio de propuestas"
        self.cell(0, 5, _txt(izquierda), align="L")
        self.set_x(self.l_margin)
        self.cell(0, 5, f"Página {self.page_no()} de {{nb}}", align="R")
        self.set_text_color(0, 0, 0)


def informe_pdf(servicio: Servicio, licitacion_id: str, criterio: str) -> bytes:
    """Arma el PDF. Lanza `NoEncontrado` o `PresetDesconocido` como los endpoints."""
    lic = servicio.licitacion(licitacion_id)
    rk = servicio.ranking(licitacion_id, criterio)
    hallazgos = servicio.hallazgos(licitacion_id)
    corrida = agente.ultima(servicio, licitacion_id)
    pp = servicio.presupuesto(licitacion_id)
    es_respaldo = servicio.resultado(licitacion_id).uf == uf_respaldo(servicio.recursos.config.uf)

    pdf = _Documento(pie_demo=bool(lic.get("ficticio")))
    pdf.add_page()
    _titulo(pdf, lic)
    _encabezado(pdf, lic, rk, es_respaldo)
    _recomendacion(pdf, lic, rk)
    _ranking(pdf, rk, lic.get("adjudicacion"))
    _presupuesto(pdf, pp)
    _moneda_iva(pdf, lic)
    _mas_barato(pdf, rk, hallazgos)
    _hallazgos(pdf, hallazgos)
    _condiciones(pdf, servicio.condiciones(licitacion_id))
    _bitacora(pdf, corrida)
    _firma(pdf)
    return bytes(pdf.output())


# --- Bloques ------------------------------------------------------------------------------

def _seccion(pdf: FPDF, titulo: str) -> None:
    if pdf.will_page_break(20):
        pdf.add_page()
    pdf.ln(3)
    pdf.set_font(FUENTE, "B", 11.5)
    pdf.cell(0, 7, _txt(titulo), new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(180, 180, 180)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    pdf.ln(2)
    pdf.set_font(FUENTE, "", 9.5)


def _parrafo(pdf: FPDF, texto: str, estilo: str = "", tam: float = 9.5) -> None:
    pdf.set_font(FUENTE, estilo, tam)
    pdf.multi_cell(0, 5, _txt(texto), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(FUENTE, "", 9.5)


def _moneda_iva(pdf: FPDF, lic: Json) -> None:
    """Nota con la moneda y el IVA con que llegó cada cotización (todo se compara neto en CLP)."""
    _parrafo(pdf, NOTA_MONEDA_IVA, "I", 8.5)
    for c in lic["cotizaciones"]:
        _parrafo(pdf, f"{c['oferente']}: {moneda_iva_texto(c)}", tam=8.5)


def _titulo(pdf: FPDF, lic: Json) -> None:
    pdf.set_font(FUENTE, "B", 16)
    pdf.cell(0, 9, _txt("Informe de adjudicación"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(FUENTE, "", 10)
    pdf.set_text_color(*GRIS_TEXTO)
    pdf.cell(0, 6, _txt(f"{lic['obra']} · {lic['nombre']}"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)


def _encabezado(pdf: FPDF, lic: Json, rk: Json, es_respaldo: bool) -> None:
    uf = lic["uf_del_dia"]
    valor_uf = f"{clp(uf['valor_clp'])},{round(uf['valor_clp'] % 1 * 100):02d}"
    nota_uf = " (valor de respaldo: mindicador.cl no respondió)" if es_respaldo else ""
    pesos = ", ".join(f"{k.replace('_', ' ')} {v}%" for k, v in rk.get("pesos", {}).items())
    filas = [
        ("Licitación", f"{lic['nombre']} ({lic['id']})"),
        ("Obra", lic["obra"]),
        ("Región / comuna", f"Región {lic['region']} · {lic['comuna']}"),
        ("Fecha de emisión", _ahora()),
        ("UF usada", f"{valor_uf} al {uf['fecha']}{nota_uf}"),
        ("Criterio", f"{rk['preset']} ({pesos})" if pesos else rk["preset"]),
    ]
    pdf.ln(2)
    with pdf.table(col_widths=(38, 142), first_row_as_headings=False, line_height=5.5,
                   borders_layout="HORIZONTAL_LINES") as tabla:
        for etiqueta, valor in filas:
            fila = tabla.row()
            fila.cell(_txt(etiqueta), style=FontFace(emphasis="BOLD"))
            fila.cell(_txt(valor))


def _recomendacion(pdf: FPDF, lic: Json, rk: Json) -> None:
    _seccion(pdf, "Recomendación y adjudicación")
    adj = lic.get("adjudicacion")
    if adj:
        _parrafo(pdf, f"Adjudicado a: {adj['oferente']} (decisión registrada el "
                      f"{adj['registrada_en']}).", "B", 11)
    else:
        _parrafo(pdf, "Borrador: sin adjudicar", "B", 11)
    filas = rk.get("oferentes") or []
    if not filas:
        _parrafo(pdf, "No hay ranking: revisa los hallazgos pendientes antes de ponderar.")
        return
    top = filas[0]
    _parrafo(pdf, f"Con el criterio {rk['preset']}, el primer lugar del ranking es "
                  f"{top['oferente']} con {top['puntaje']} puntos, monto ofertado "
                  f"{clp(top['ofertado'])} y monto ajustado {clp(top['ajustado'])}.")
    if adj and adj["oferente"] != top["oferente"]:
        _parrafo(pdf, f"La adjudicación ({adj['oferente']}) no coincide con el primer lugar "
                      "del ranking: la persona que firma deja constancia de sus razones.", "I")


def _ranking(pdf: FPDF, rk: Json, adj: Json | None) -> None:
    _seccion(pdf, "Ranking de ofertas")
    encabezado = ("Lugar", "Oferente", "Ofertado", "Ajustado", "Lugar en papel",
                  "Lugar ajustado", "Puntaje")
    pdf.set_font(FUENTE, "", 9)
    with pdf.table(col_widths=(14, 50, 30, 30, 20, 20, 16), line_height=5,
                   text_align=("CENTER", "LEFT", "RIGHT", "RIGHT", "CENTER", "CENTER",
                               "CENTER"), headings_style=ESTILO_ENCABEZADO) as tabla:
        _fila(tabla, encabezado)
        for o in rk.get("oferentes") or []:
            nombre = o["oferente"] + (" (adjudicado)" if adj and adj["oferente"] ==
                                      o["oferente"] else "")
            _fila(tabla, (o["posicion"], nombre, clp(o["ofertado"]), clp(o["ajustado"]),
                          o["posicion_por_precio"], o["posicion_ajustado"], o["puntaje"]))
    _parrafo(pdf, "Monto ajustado: el ofertado más lo omitido o mal cuantificado según los "
                  "hallazgos no descartados. Lugar en papel: orden por monto ofertado.",
             "I", 8)


def _signo(valor: float) -> str:
    return "+" if valor > 0 else ""


def _presupuesto(pdf: FPDF, pp: Json) -> None:
    """Una línea por oferente contra el presupuesto del estudio y las alertas si las hay."""
    _seccion(pdf, "Contra el presupuesto del estudio")
    if pp["total"] is None:
        _parrafo(pdf, "Sin presupuesto del estudio cargado: no hay contra qué comparar.")
        return
    marca = " (FICTICIO, datos de demo)" if pp["ficticio"] else ""
    _parrafo(pdf, f"Presupuesto del estudio: {clp(pp['total'])}{marca}.", "B")
    for o in pp["oferentes"]:
        vs = o["vs_presupuesto"]
        if not vs:
            continue
        dif = vs["diferencia_clp"]
        texto = (f"{o['oferente']}: ofertado {clp(o['ofertado'])}, {'-' if dif < 0 else _signo(dif)}{clp(abs(dif))} "
                 f"({_signo(dif)}{_cl(vs['diferencia_pct'])}%) "
                 f"{'sobre' if dif > 0 else 'bajo'} el presupuesto")
        aj = o["vs_presupuesto_ajustado"]
        if aj and o["ajustado"] != o["ofertado"]:
            texto += (f"; ajustado {clp(o['ajustado'])} "
                      f"({_signo(aj['diferencia_pct'])}{_cl(aj['diferencia_pct'])}%)")
        _parrafo(pdf, texto + ".")
    for a in pp["alertas_presupuesto"]:
        _parrafo(pdf, f"Alerta: {a['mensaje']}", "B")
    for nota in pp["notas"]:
        _parrafo(pdf, nota, "I", 8)


def _mas_barato(pdf: FPDF, rk: Json, hallazgos: Sequence[Json]) -> None:
    filas = rk.get("oferentes") or []
    barato = next((o for o in filas if o["posicion_por_precio"] == 1), None)
    if barato is None or barato["posicion"] == 1:
        return
    top = filas[0]
    _seccion(pdf, "Por qué la oferta más barata en papel no quedó primera")
    alza = barato["ajustado"] - barato["ofertado"]
    texto = (f"{barato['oferente']} ofertó el menor monto ({clp(barato['ofertado'])}) pero "
             f"queda en el lugar {barato['posicion']} con el criterio {rk['preset']} "
             f"({barato['puntaje']} pts contra {top['puntaje']} de {top['oferente']}).")
    if alza > 0:
        texto += (f" Su monto ajustado sube a {clp(barato['ajustado'])} (+{clp(alza)}) y pasa "
                  f"al lugar {barato['posicion_ajustado']} por precio.")
    _parrafo(pdf, texto)
    _parrafo(pdf, f"Puntaje por criterio ({barato['oferente']} vs {top['oferente']}): "
                  + _comparar_criterios(barato, top) + f". Historial: {barato['historial']}.")
    condiciones = _por_condiciones(rk, barato, top)
    if condiciones:
        _parrafo(pdf, condiciones)
    propios = [h for h in hallazgos
               if h["oferente"] == barato["oferente"] and h["estado"] != "descartada"]
    if propios:
        pdf.ln(1)
        _tabla_hallazgos(pdf, propios, con_oferente=False)


def _por_condiciones(rk: Json, barato: Json, top: Json) -> str | None:
    """Con el preset `integral`, cómo pesan las condiciones comerciales de la más barata."""
    if "condiciones" not in (rk.get("pesos") or {}):
        return None
    pesan = [a["texto"] for a in barato.get("alertas_comerciales") or [] if a["puntos"] > 0]
    if not pesan:
        return (f"Con el criterio {rk['preset']} también pesan las condiciones comerciales y el "
                f"presupuesto; las de {barato['oferente']} no le restan puntos.")
    mio = barato["por_criterio"].get("condiciones")
    otro = top["por_criterio"].get("condiciones")
    cifras = (f" ({_cl(mio)} pts contra {_cl(otro)} de {top['oferente']})"
              if mio is not None and otro is not None else "")
    return (f"Con el criterio {rk['preset']} también pesan sus condiciones comerciales{cifras}: "
            + "; ".join(pesan) + ".")


def _comparar_criterios(a: Json, b: Json) -> str:
    def valor(x: float | None) -> str:
        return "s/d" if x is None else _cl(x)
    return "; ".join(f"{k.replace('_', ' ')} {valor(v)} vs {valor(b['por_criterio'].get(k))}"
                     for k, v in (a.get("por_criterio") or {}).items())


def _hallazgos(pdf: FPDF, hallazgos: Sequence[Json]) -> None:
    _seccion(pdf, "Hallazgos y decisión de la persona")
    if not hallazgos:
        _parrafo(pdf, "Sin hallazgos en los pasos 03, 04 y 05.")
        return
    conteo = {e: sum(1 for h in hallazgos if h["estado"] == e) for e in DECISION_DE}
    _parrafo(pdf, f"{len(hallazgos)} hallazgos: {conteo['confirmada']} confirmados, "
                  f"{conteo['descartada']} descartados y {conteo['pendiente']} sin decisión.")
    pdf.ln(1)
    _tabla_hallazgos(pdf, hallazgos, con_oferente=True)


def _tabla_hallazgos(pdf: FPDF, hallazgos: Sequence[Json], con_oferente: bool) -> None:
    if con_oferente:
        anchos: tuple[int, ...] = (20, 22, 28, 38, 38, 18, 16)
        encabezado = ("Tipo", "Oferente", "Partida", "Detalle", "Fuente", "Impacto",
                      "Decisión")
    else:
        anchos = (22, 34, 44, 46, 18, 16)
        encabezado = ("Tipo", "Partida", "Detalle", "Fuente", "Impacto", "Decisión")
    alinear = ("LEFT",) * (len(anchos) - 2) + ("RIGHT", "LEFT")
    pdf.set_font(FUENTE, "", 7.5)
    with pdf.table(col_widths=anchos, line_height=3.8, text_align=alinear,
                   headings_style=ESTILO_ENCABEZADO) as tabla:
        _fila(tabla, encabezado)
        for h in hallazgos:
            partida = " · ".join(x for x in (h.get("codigo"), h.get("partida_nombre")) if x)
            celdas = [TIPO_DE.get(h["tipo"], h["tipo"]), partida, _detalle(h),
                      _fuente(h) or "s/d", clp(h.get("diferencia_clp")) if
                      h.get("diferencia_clp") else "-", DECISION_DE.get(h["estado"],
                                                                        h["estado"])]
            if con_oferente:
                celdas.insert(1, h.get("oferente_corto") or h["oferente"])
            _fila(tabla, celdas)
    pdf.set_font(FUENTE, "", 9.5)


def _pct(d: Json | None) -> str:
    return f"{d['valor']:g}%" if d else "s/d"


def _celdas_condiciones(o: Json) -> list[object]:
    validez = o.get("validez")
    vence = (f"{validez['dias']} días" if validez and validez.get("dias") is not None else "")
    if validez and validez.get("vence_el"):
        vence = f"{vence} (vence {_fecha_corta(validez['vence_el'])})".strip()
    garantias = " · ".join(f"{n} {_pct(o.get(k))}" for n, k in (("ret.", "retencion_pct"),
                                                                 ("boleta", "garantia_pct"))
                           if o.get(k))
    iva = o.get("iva_incluido")
    excl = "; ".join(e["texto"] for e in o["exclusiones"])
    sin_leer = "; ".join(n["texto"] for n in o["exclusiones_texto"])
    if sin_leer:
        excl = f"{excl}; sin interpretar: «{sin_leer}»" if excl else f"Sin interpretar: «{sin_leer}»"
    return [o["oferente_corto"], f"{o['plazo_dias']['valor']} días" if o.get("plazo_dias")
            else "s/d", vence or "s/d", _pct(o.get("anticipo_pct")), garantias or "-",
            (o.get("reajuste") or {}).get("valor", "s/d"),
            ("incluido" if iva["valor"] else "neto") if iva else "s/d", excl or "-"]


def _fecha_corta(iso: str) -> str:
    return f"{iso[8:10]}-{iso[5:7]}-{iso[:4]}"


def _condiciones(pdf: FPDF, cuadro: Json) -> None:
    """Sección corta: condiciones comerciales y exclusiones de cada oferente."""
    _seccion(pdf, "Condiciones comerciales")
    plazo = cuadro.get("plazo_estudio_dias")
    adj = cuadro.get("adjudicacion_probable")
    marco = " · ".join(x for x in (f"plazo del estudio {plazo} días" if plazo else None,
                                   f"adjudicación probable {_fecha_corta(adj)}" if adj else None)
                       if x)
    _parrafo(pdf, "Mismo monto no es misma oferta: plazo, validez, anticipo y exclusiones de "
                  f"cada cotización, leídos de sus notas{f' ({marco})' if marco else ''}.")
    pdf.ln(1)
    pdf.set_font(FUENTE, "", 7.5)
    with pdf.table(col_widths=(20, 16, 28, 15, 24, 15, 13, 49), line_height=3.8,
                   text_align="LEFT", headings_style=ESTILO_ENCABEZADO) as tabla:
        _fila(tabla, ("Oferente", "Plazo", "Validez", "Anticipo", "Garantías", "Reajuste",
                      "IVA", "Exclusiones"))
        for o in cuadro["oferentes"]:
            _fila(tabla, _celdas_condiciones(o))
    pdf.set_font(FUENTE, "", 9.5)


def _bitacora(pdf: FPDF, corrida: Json | None) -> None:
    _seccion(pdf, "Bitácora del agente")
    if corrida is None:
        _parrafo(pdf, "El agente aún no revisa esta licitación: no hay corrida guardada.")
    else:
        modelo = (f"{corrida.get('proveedor') or ''} {corrida.get('modelo') or ''}".strip()
                  if corrida.get("modo") == "modelo" else "guion determinista, sin modelo")
        _parrafo(pdf, f"Última corrida: {_fecha_local(corrida.get('creada_en'))} · "
                      f"{len(corrida.get('pasos') or [])} pasos · modelo: {modelo}.")
        if corrida.get("resumen"):
            _parrafo(pdf, f"Resumen: {textos.resumen_vigente(corrida['resumen'])}")
        if corrida.get("recomendacion"):
            _parrafo(pdf, f"Recomendación del agente: {corrida['recomendacion']}")
    _parrafo(pdf, NOTA_AGENTE, "B")


def _fecha_local(iso: str | None) -> str:
    """ISO en UTC -> `dd-mm-aaaa HH:MM` en hora de Chile (o el texto tal cual si no se lee)."""
    if not iso:
        return "s/d"
    try:
        zona = ZoneInfo("America/Santiago")
        return datetime.fromisoformat(iso).astimezone(zona).strftime("%d-%m-%Y %H:%M")
    except (ValueError, ZoneInfoNotFoundError):
        return iso


def _firma(pdf: FPDF) -> None:
    if pdf.will_page_break(45):
        pdf.add_page()
    pdf.ln(18)
    x = pdf.l_margin
    pdf.line(x, pdf.get_y(), x + 75, pdf.get_y())
    pdf.ln(1.5)
    pdf.set_font(FUENTE, "B", 10)
    pdf.cell(75, 5, "Jefe/a de Estudios", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(FUENTE, "", 9.5)
    for etiqueta in ("Nombre:", "Fecha:"):
        pdf.ln(4)
        pdf.cell(18, 5, etiqueta)
        pdf.line(x + 18, pdf.get_y() + 4.5, x + 75, pdf.get_y() + 4.5)
        pdf.ln(5)


def _fila(tabla: Any, celdas: Sequence[object]) -> None:
    fila = tabla.row()
    for celda in celdas:
        fila.cell(_txt(celda))
