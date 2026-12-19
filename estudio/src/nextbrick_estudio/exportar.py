"""Cuadro comparativo de una licitación en Excel, para adjuntarlo a la adjudicación.

Sale de las mismas funciones que la API (`Servicio.licitacion`, `.ranking`, `.hallazgos` y
el resultado de los pasos 01–05): no recalcula nada. Tres hojas: Resumen, Partidas y Hallazgos.

Los montos llevan formato `$ #,##0`: Excel muestra el separador de miles según la
configuración regional, así que en un equipo en español de Chile sale con punto.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime, timezone
from io import BytesIO
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from nextbrick_estudio import respuesta_oferente
from nextbrick_estudio.indice import cotizo, globales, partidas
from nextbrick_estudio.modelos import Resultado, TipoLinea
from nextbrick_estudio.servicio import Servicio
from nextbrick_estudio.uf import uf_respaldo

MIME_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
FMT_CLP = '"$" #,##0'
FMT_CANT = "#,##0.##"
FMT_PCT = "0%"
FMT_PCT1 = "0.0%"
NEGRITA = Font(bold=True)
GRIS = Font(italic=True, color="666666")
RELLENO_OMISION = PatternFill("solid", start_color="F8D7DA")
RELLENO_DIFERENCIA = PatternFill("solid", start_color="FFF3CD")
RELLENO_ENCABEZADO = PatternFill("solid", start_color="E9ECEF")
PIE_DEMO = "Datos de demo ficticios"
ANCHO_MIN, ANCHO_MAX = 8, 60

ESTADOS = ("pendiente", "confirmada", "descartada")
DECISION_DE = {"pendiente": "Sin decisión", "confirmada": "Confirmó", "descartada": "Descartó"}
TIPO_DE = {
    "codigo_dudoso": "Partida dudosa", "cantidad_baja": "Cantidad baja",
    "cantidad_alta": "Cantidad alta", "omision": "Omisión",
    "global_sin_desglose": "Global sin desglose", "precio_fuera_de_rango": "Precio fuera de rango",
    "ficha_proveedor": "Ficha del proveedor", "iva_o_moneda": "IVA o moneda",
    "exclusion": "Exclusión", "validez_corta": "Validez corta", "anticipo_alto": "Anticipo alto",
    "plazo_mayor": "Plazo mayor",
}
# Hallazgos que marcan una celda de la hoja Partidas como «diferencia».
TIPOS_DIFERENCIA = {"cantidad_baja", "cantidad_alta", "precio_fuera_de_rango", "codigo_dudoso",
                    "global_sin_desglose"}

TIPOS_CONDICIONES = {"exclusion", "validez_corta", "anticipo_alto", "plazo_mayor"}
SI_NO = {True: "Incluido", False: "No incluido (neto)"}

Json = dict[str, Any]

# Inyección de fórmulas (CSV/Excel injection): un texto de terceros que empieza así puede
# ejecutarse como fórmula al abrir o reeditar la celda. Se le antepone «'».
INICIOS_FORMULA = ("=", "+", "-", "@", "\t", "\r")
_NUMERO_EN_TEXTO = re.compile(r"^[+-]?\d[\d.,\s]*%?$")


def nombre_archivo(licitacion_id: str, criterio: str) -> str:
    return f"cuadro-{licitacion_id}-{criterio}.xlsx"


def cuadro_xlsx(servicio: Servicio, licitacion_id: str, criterio: str) -> bytes:
    """Arma el libro. Lanza `NoEncontrado` o `PresetDesconocido` como los endpoints."""
    lic = servicio.licitacion(licitacion_id)
    rk = servicio.ranking(licitacion_id, criterio)
    hallazgos = servicio.hallazgos(licitacion_id)
    r = servicio.resultado(licitacion_id)
    es_respaldo = r.uf == uf_respaldo(servicio.recursos.config.uf)
    pp = servicio.presupuesto(licitacion_id)

    libro = Workbook()
    _hoja_resumen(libro.active, lic, rk, hallazgos, criterio, es_respaldo)
    _presupuesto_resumen(libro.active, rk, pp)
    _hoja_partidas(libro.create_sheet("Partidas"), r, hallazgos)
    _presupuesto_partidas(libro["Partidas"], r, pp)
    _hoja_hallazgos(libro.create_sheet("Hallazgos"), hallazgos,
                    respuesta_oferente.estados(servicio.repo, licitacion_id))
    _hoja_condiciones(libro.create_sheet("Condiciones"), servicio.condiciones(licitacion_id))
    if lic["ficticio"]:
        for hoja in libro.worksheets:
            _pie(hoja)
    _neutralizar_formulas(libro)
    salida = BytesIO()
    libro.save(salida)
    return salida.getvalue()


def texto_seguro(valor: Any) -> Any:
    """Neutraliza un texto que Excel tomaría como fórmula; números y textos numéricos («-12,5»,
    «+3%») quedan iguales."""
    if not isinstance(valor, str) or not valor.startswith(INICIOS_FORMULA):
        return valor
    if _NUMERO_EN_TEXTO.match(valor):
        return valor
    return "'" + valor


def _neutralizar_formulas(libro: Workbook) -> None:
    """Ninguna celda del cuadro es fórmula: todo texto (de oferentes, nombres de archivo,
    respuestas) se escribe como texto."""
    for hoja in libro.worksheets:
        for fila in hoja.iter_rows():
            for celda in fila:
                seguro = texto_seguro(celda.value)
                if seguro is not celda.value or celda.data_type == "f":
                    celda.value = seguro
                    celda.data_type = "s"


# --- Resumen -------------------------------------------------------------------------------

def _ahora() -> str:
    try:
        zona = ZoneInfo("America/Santiago")
    except ZoneInfoNotFoundError:
        zona = timezone.utc
    return datetime.now(zona).strftime("%d-%m-%Y %H:%M")


def _conteo(hallazgos: Iterable[Json]) -> dict[str, dict[str, int]]:
    """Por oferente: cuántos hallazgos hay en cada estado."""
    conteo: dict[str, dict[str, int]] = {}
    for h in hallazgos:
        previo = conteo.get(h["oferente"], dict.fromkeys(ESTADOS, 0))
        conteo = {**conteo, h["oferente"]: {**previo, h["estado"]: previo.get(h["estado"], 0) + 1}}
    return conteo


def _hoja_resumen(hoja: Worksheet, lic: Json, rk: Json, hallazgos: Sequence[Json],
                  criterio: str, es_respaldo: bool) -> None:
    hoja.title = "Resumen"
    uf = lic["uf_del_dia"]
    adj = lic.get("adjudicacion")
    datos = [
        ("Licitación", f"{lic['nombre']} · {lic['obra']} ({lic['id']})"),
        ("Comuna", f"{lic['comuna']} (región {lic['region']})"),
        ("Generado", _ahora()),
        ("UF usada", uf["valor_clp"]),
        ("Fecha UF", uf["fecha"] + (" · valor de respaldo (mindicador.cl no respondió)"
                                    if es_respaldo else "")),
        ("Criterio", criterio),
        ("Adjudicado a", f"{adj['oferente']} ({adj['registrada_en']})" if adj else "Sin adjudicar"),
    ]
    hoja.append(["Cuadro comparativo de ofertas"])
    hoja["A1"].font = Font(bold=True, size=14)
    for etiqueta, valor in datos:
        hoja.append([etiqueta, valor])
        hoja.cell(row=hoja.max_row, column=1).font = NEGRITA
    hoja.cell(row=5, column=2).number_format = '"$" #,##0.00'
    hoja.append([])

    encabezado = ["Lugar", "Oferente", "Puntaje", "Monto ofertado", "Monto ajustado",
                  "Lugar por precio ofertado", "Lugar por precio ajustado", "N° hallazgos",
                  "Pendientes", "Confirmados", "Descartados", "Adjudicado",
                  "Moneda e IVA de origen"]
    fila_enc = hoja.max_row + 1
    _encabezado(hoja, fila_enc, encabezado)
    conteo = _conteo(hallazgos)
    origen = {c["oferente"]: moneda_iva_texto(c) for c in lic["cotizaciones"]}
    for o in rk["oferentes"]:
        c = conteo.get(o["oferente"], dict.fromkeys(ESTADOS, 0))
        hoja.append([o["posicion"], o["oferente"], o["puntaje"], o["ofertado"], o["ajustado"],
                     o["posicion_por_precio"], o["posicion_ajustado"], sum(c.values()),
                     c["pendiente"], c["confirmada"], c["descartada"],
                     "Sí" if adj and adj["oferente"] == o["oferente"] else "",
                     origen.get(o["oferente"], "")])
        for col in (4, 5):
            hoja.cell(row=hoja.max_row, column=col).number_format = FMT_CLP
    hoja.freeze_panes = "A2"
    _anchos(hoja, desde=fila_enc)
    hoja.append([])
    hoja.append(["El monto ajustado suma lo omitido o mal cuantificado según los hallazgos no "
                 "descartados. Brickies no adjudica: la decisión es de la persona."])
    hoja.cell(row=hoja.max_row, column=1).font = GRIS
    hoja.append([NOTA_MONEDA_IVA])
    hoja.cell(row=hoja.max_row, column=1).font = GRIS


NOTA_MONEDA_IVA = ("Todos los montos se comparan netos y en pesos: las cotizaciones en UF se "
                   "convierten con la UF del día de recepción y las que traían IVA se dividen "
                   "por 1,19 (columna «Moneda e IVA de origen»).")


def _uf_cl(valor: float) -> str:
    return f"{valor:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def moneda_iva_texto(c: Mapping[str, Any]) -> str:
    """«UF a $39.643,56 (2026-12-18) · IVA neto», «CLP · IVA incluido (se dividió por 1,19)»."""
    moneda, iva = c.get("moneda_original"), c.get("iva_original")
    if moneda is None:
        return "Sin dato"
    uf = c.get("uf_usada")
    texto_moneda = (f"UF a ${_uf_cl(uf['valor_clp'])} ({uf['fecha']})" if moneda == "UF" and uf
                    else moneda)
    texto_iva = {"incluido": "IVA incluido (se dividió por 1,19)", "neto": "IVA neto",
                 "exento": "exento de IVA", "desconocido": "IVA sin indicar"}.get(iva, str(iva))
    manual = " · corregido por una persona" if c.get("normalizacion_manual") else ""
    return f"{texto_moneda} · {texto_iva}{manual}"


def _pct(valor: float | None) -> float | None:
    return None if valor is None else valor / 100


def _presupuesto_resumen(hoja: Worksheet, rk: Json, pp: Json) -> None:
    """Columnas nuevas al final de la tabla del ranking: diferencia contra el presupuesto."""
    fila_enc = next((c.row for c in hoja["B"] if c.value == "Oferente"), None)
    if fila_enc is None:
        return
    col = max(c.column for c in hoja[fila_enc] if c.value is not None) + 1
    for i, titulo in enumerate(("Dif. vs presupuesto $", "Dif. vs presupuesto %")):
        celda = hoja.cell(row=fila_enc, column=col + i, value=titulo)
        celda.font, celda.fill = NEGRITA, RELLENO_ENCABEZADO
        celda.alignment = Alignment(wrap_text=True, vertical="center")
    por_oferente = {o["oferente"]: o for o in pp["oferentes"]}
    for n, o in enumerate(rk["oferentes"], start=fila_enc + 1):
        vs = (por_oferente.get(o["oferente"]) or {}).get("vs_presupuesto")
        hoja.cell(row=n, column=col, value=vs["diferencia_clp"] if vs else None
                  ).number_format = FMT_CLP
        hoja.cell(row=n, column=col + 1, value=_pct(vs["diferencia_pct"]) if vs else None
                  ).number_format = FMT_PCT1
    hoja.append([])
    if pp["total"] is None:
        hoja.append(["Presupuesto del estudio", "Sin presupuesto cargado"])
    else:
        marca = " (FICTICIO, demo)" if pp["ficticio"] else ""
        hoja.append(["Presupuesto del estudio", pp["total"], f"origen: {pp['origen']}{marca}"])
        hoja.cell(row=hoja.max_row, column=2).number_format = FMT_CLP
    hoja.cell(row=hoja.max_row, column=1).font = NEGRITA
    for a in pp["alertas_presupuesto"]:
        hoja.append(["Alerta de presupuesto", a["mensaje"]])
        hoja.cell(row=hoja.max_row, column=1).font = NEGRITA


# --- Partidas ------------------------------------------------------------------------------

def _marcas(hallazgos: Iterable[Json]) -> dict[tuple[str, str], str]:
    """(oferente, código) -> «omision» o «diferencia», sin los hallazgos descartados."""
    marcas: dict[tuple[str, str], str] = {}
    for h in hallazgos:
        if h["estado"] == "descartada" or not h.get("codigo"):
            continue
        clave = (h["oferente"], h["codigo"])
        if h["tipo"] == "omision":
            marcas = {**marcas, clave: "omision"}
        elif h["tipo"] in TIPOS_DIFERENCIA and clave not in marcas:
            marcas = {**marcas, clave: "diferencia"}
    return marcas


def _hoja_partidas(hoja: Worksheet, r: Resultado, hallazgos: Sequence[Json]) -> None:
    cotizaciones = r.cotizaciones
    fijas = ["Código Brickies", "Descripción", "Unidad", "Cantidad estudio"]
    por_oferente = [f"{c.recepcion.corto} · {campo}" for c in cotizaciones
                    for campo in ("cantidad", "P.U.", "total")]
    _encabezado(hoja, 1, fijas + por_oferente)
    vistas = [(c, partidas(c), globales(c)) for c in cotizaciones]
    marcas = _marcas(hallazgos)
    items = [l for l in r.itemizado if l.codigo and l.cruda.tipo == TipoLinea.PARTIDA]
    for item in items:
        fila = [item.codigo, r.nombres_partidas.get(item.codigo) or item.cruda.descripcion,
                item.unidad, item.cruda.cantidad]
        for c, ps, gs in vistas:
            p = ps.get(item.codigo)
            if p is not None:
                fila += [p.cantidad, p.pu, p.total]
            elif item.codigo in gs:
                fila += ["global", None, gs[item.codigo].cruda.total]
            elif cotizo(c, item.codigo):
                fila += ["partida dudosa", None, None]
            else:
                fila += ["no cotizó", None, None]
        hoja.append(fila)
        n = hoja.max_row
        hoja.cell(row=n, column=4).number_format = FMT_CANT
        for i, (c, _, _) in enumerate(vistas):
            col = len(fijas) + 1 + 3 * i
            hoja.cell(row=n, column=col).number_format = FMT_CANT
            hoja.cell(row=n, column=col + 1).number_format = FMT_CLP
            hoja.cell(row=n, column=col + 2).number_format = FMT_CLP
            marca = marcas.get((c.oferente, item.codigo))
            if marca:
                relleno = RELLENO_OMISION if marca == "omision" else RELLENO_DIFERENCIA
                for k in range(3):
                    hoja.cell(row=n, column=col + k).fill = relleno
    _fila_totales(hoja, cotizaciones, len(fijas))
    hoja.freeze_panes = "C2"
    _anchos(hoja, desde=1)
    hoja.append([])
    hoja.append(["Leyenda: rojo = omisión; amarillo = diferencia de cantidad, precio o partida "
                 "dudosa (hallazgos no descartados)."])
    hoja.cell(row=hoja.max_row, column=1).font = GRIS


def _presupuesto_partidas(hoja: Worksheet, r: Resultado, pp: Json) -> None:
    """Columnas nuevas al final: P.U. y total del presupuesto y la desviación de cada oferente."""
    col = 4 + 3 * len(r.cotizaciones) + 1
    titulos = ["P.U. presupuesto", "Total presupuesto"] + [
        f"{c.recepcion.corto} · vs presupuesto %" for c in r.cotizaciones]
    for i, titulo in enumerate(titulos):
        celda = hoja.cell(row=1, column=col + i, value=titulo)
        celda.font, celda.fill = NEGRITA, RELLENO_ENCABEZADO
        celda.alignment = Alignment(wrap_text=True, vertical="center")
    por_codigo = {p["codigo"]: p for p in pp["partidas"]}
    for fila in hoja.iter_rows(min_row=2):
        p = por_codigo.get(fila[0].value)
        if p is None:
            if fila[1].value == "Neto ofertado" and pp["total"] is not None:
                celda = hoja.cell(row=fila[0].row, column=col + 1, value=pp["total"])
                celda.number_format, celda.font = FMT_CLP, NEGRITA
            continue
        n = fila[0].row
        hoja.cell(row=n, column=col, value=p["pu_estimado_clp"]).number_format = FMT_CLP
        hoja.cell(row=n, column=col + 1, value=p["total_estimado_clp"]).number_format = FMT_CLP
        desv = {o["oferente"]: o["desviacion_pct"] for o in p["oferentes"]}
        for i, c in enumerate(r.cotizaciones):
            hoja.cell(row=n, column=col + 2 + i, value=_pct(desv.get(c.oferente))
                      ).number_format = FMT_PCT1
    if pp["ficticio"]:
        hoja.append(["Presupuesto FICTICIO de la demo (mediana del histórico demo × cantidad)."])
        hoja.cell(row=hoja.max_row, column=1).font = GRIS


def _fila_totales(hoja: Worksheet, cotizaciones: Sequence[Any], n_fijas: int) -> None:
    fila: list[Any] = ["", "Neto ofertado", "", ""]
    for c in cotizaciones:
        fila += ["", "", c.neto_ofertado]
    hoja.append(fila)
    n = hoja.max_row
    for celda in hoja[n]:
        celda.font = NEGRITA
    for i in range(len(cotizaciones)):
        hoja.cell(row=n, column=n_fijas + 3 + 3 * i).number_format = FMT_CLP


# --- Hallazgos -----------------------------------------------------------------------------

def _cl(valor: float | None) -> str:
    """Número con punto de miles y coma decimal (formato chileno), para textos."""
    if valor is None:
        return "s/d"
    texto = f"{valor:,.1f}".rstrip("0").rstrip(".") if valor % 1 else f"{valor:,.0f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def _detalle(h: Json) -> str:
    unidad = h.get("unidad") or ""
    valor, ref = _cl(h.get("valor")), _cl(h.get("referencia"))
    if h["tipo"] == "ficha_proveedor":
        if h.get("resumen_readjudicaciones"):
            return str(h["resumen_readjudicaciones"])
        return f"PPC {valor} vs referencia {ref}"
    if h["tipo"] == "codigo_dudoso":
        return f"«{h.get('texto_original')}» → candidato {h.get('codigo')}"
    if h["tipo"] == "omision":
        return f"No cotizó; los demás cotizan {ref} {unidad}".strip()
    if h["tipo"] == "global_sin_desglose":
        return f"Global por ${valor} sin desglose; el estudio pide {ref} {unidad}".strip()
    if h["tipo"] in TIPOS_CONDICIONES:
        return f"«{h.get('texto_original')}» ({valor} vs {ref} {unidad.lower()})"
    if h["tipo"] == "precio_fuera_de_rango":
        return (f"P.U. ${_cl(h.get('pu_ofertado'))} vs mediana histórica "
                f"${_cl(h.get('pu_historico_mediana'))}")
    if h["tipo"] == "iva_o_moneda":
        if h.get("motivo") == "sospecha_iva":
            return (f"IVA sin indicar y P.U. {_cl(h.get('delta_pct'))}% sobre los demás: "
                    f"¿trae IVA? Neto ${valor}; sin IVA serían ${ref}")
        origen = moneda_iva_texto(h.get("moneda_iva") or {})
        return f"Venía en {origen}: {valor} {unidad} → ${ref} neto".strip()
    delta = (f" ({'+' if h['delta_pct'] > 0 else ''}{_cl(h['delta_pct'])}%)"
             if h.get("delta_pct") is not None else "")
    return f"{valor} vs {ref} {unidad}{delta}".strip()


def _fuente(h: Json) -> str:
    f = h.get("fuente") or {}
    origen = " · ".join(str(x) for x in (f.get("archivo"), f.get("hoja"),
                                         f"fila {f['fila']}" if f.get("fila") else None) if x)
    textos = "; ".join(x["texto"] for x in h.get("fuentes") or [])
    return " — ".join(x for x in (origen, textos) if x)


def _consulta(c: Mapping[str, Any] | None) -> str:
    """Estado de la consulta al oferente, con la fecha y el resumen de su respuesta."""
    if c is None:
        return "Sin consulta"
    if c["estado"] == "borrador":
        return "Borrador"
    if c["estado"] == "enviada":
        return f"Enviada {(c.get('envio') or {}).get('enviada_en', '')[:10]}".strip()
    ultima = (c.get("respuestas") or [{}])[-1]
    return f"Respondida {ultima.get('recibida_en', '')[:10]}: {ultima.get('resumen', '')}"


def _hoja_hallazgos(hoja: Worksheet, hallazgos: Sequence[Json],
                    consultas: Mapping[str, Mapping[str, Any]]) -> None:
    _encabezado(hoja, 1, ["Tipo", "Oferente", "Partida", "Detalle", "Fuente", "Impacto $",
                          "Confianza", "Estado", "Decisión de la persona",
                          "Consulta al oferente"])
    for h in hallazgos:
        partida = " · ".join(x for x in (h.get("codigo"), h.get("partida_nombre")) if x)
        hoja.append([TIPO_DE.get(h["tipo"], h["tipo"]), h["oferente"], partida, _detalle(h),
                     _fuente(h), h.get("diferencia_clp"), h.get("confianza"), h["estado"],
                     DECISION_DE.get(h["estado"], h["estado"]),
                     _consulta(consultas.get(h["id"]))])
        n = hoja.max_row
        hoja.cell(row=n, column=6).number_format = FMT_CLP
        hoja.cell(row=n, column=7).number_format = FMT_PCT
        for col in (4, 5):
            hoja.cell(row=n, column=col).alignment = Alignment(wrap_text=True, vertical="top")
    hoja.freeze_panes = "A2"
    _anchos(hoja, desde=1)


# --- Condiciones ---------------------------------------------------------------------------

def _valor(d: Json | None, sufijo: str = "") -> object:
    return None if d is None else (f"{_cl(d['valor'])}{sufijo}" if sufijo else d["valor"])


def _fila_condiciones(o: Json) -> list[object]:
    validez = o.get("validez") or {}
    iva = o.get("iva_incluido")
    excl = "; ".join(f"{e['texto']}" + (f" (itemizado: {', '.join(e['pide_el_itemizado'])})"
                                        if e["pide_el_itemizado"] else "")
                     for e in o["exclusiones"])
    fuentes = {" · ".join(str(v) for v in (x["fuente"]["archivo"], x["fuente"].get("hoja")) if v)
               for x in (o.get(k) for k in ("plazo_dias", "validez", "anticipo_pct")) if x}
    return [o["oferente"], _valor(o.get("plazo_dias")), validez.get("dias"),
            validez.get("vence_el"), _valor(o.get("forma_pago")),
            _valor(o.get("anticipo_pct"), "%"), _valor(o.get("retencion_pct"), "%"),
            _valor(o.get("garantia_pct"), "%"), _valor(o.get("reajuste")),
            SI_NO.get(iva["valor"]) if iva else None, excl or None,
            "; ".join(n["texto"] for n in o["exclusiones_texto"]) or None,
            o.get("interpretado_por"), ", ".join(sorted(fuentes)) or None]


def _hoja_condiciones(hoja: Worksheet, cuadro: Json) -> None:
    _encabezado(hoja, 1, ["Oferente", "Plazo (días)", "Validez (días)", "Vence el",
                          "Forma de pago", "Anticipo", "Retención", "Boleta de garantía",
                          "Reajuste", "IVA", "Exclusiones", "Texto sin interpretar",
                          "Interpretado por", "Fuente"])
    for o in cuadro["oferentes"]:
        hoja.append(_fila_condiciones(o))
        for col in (5, 11, 12):
            hoja.cell(row=hoja.max_row, column=col).alignment = Alignment(wrap_text=True,
                                                                          vertical="top")
    hoja.append([])
    hoja.append([cuadro["nota"]])
    hoja.cell(row=hoja.max_row, column=1).font = GRIS
    hoja.freeze_panes = "B2"
    _anchos(hoja, desde=1)


# --- Formato común -------------------------------------------------------------------------

def _encabezado(hoja: Worksheet, fila: int, titulos: Sequence[str]) -> None:
    for col, titulo in enumerate(titulos, start=1):
        celda = hoja.cell(row=fila, column=col, value=titulo)
        celda.font = NEGRITA
        celda.fill = RELLENO_ENCABEZADO
        celda.alignment = Alignment(wrap_text=True, vertical="center")


def _anchos(hoja: Worksheet, desde: int) -> None:
    """Ancho por columna según el contenido (desde la fila de encabezado), acotado."""
    largos: Mapping[int, int] = {}
    for fila in hoja.iter_rows(min_row=desde):
        for celda in fila:
            if celda.value is None:
                continue
            texto = f"{celda.value:,.0f}" if isinstance(celda.value, float) else str(celda.value)
            largos = {**largos, celda.column: max(largos.get(celda.column, 0), len(texto) + 2)}
    for col, largo in largos.items():
        hoja.column_dimensions[get_column_letter(col)].width = max(ANCHO_MIN,
                                                                   min(ANCHO_MAX, largo))


def _pie(hoja: Worksheet) -> None:
    hoja.append([])
    hoja.append([PIE_DEMO])
    hoja.cell(row=hoja.max_row, column=1).font = GRIS
    hoja.oddFooter.center.text = PIE_DEMO
