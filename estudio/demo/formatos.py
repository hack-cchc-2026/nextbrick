"""Cómo escribe su cotización cada oferente de la demo: cuatro formatos distintos a propósito."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import NamedTuple

from openpyxl import Workbook

GG_PCT, UTILIDAD_PCT, IVA_PCT = 0.08, 0.07, 0.19
# Textos por defecto (la licitación «Mirador del Puerto»); otra licitación los pasa en `oferente`.
OBRA, ESPECIALIDAD = "Mirador del Puerto", "Instalaciones sanitarias"
SIN_CODIGO = frozenset({"NB-SOP-ACE-000", "NB-PRU-HID-000"})


class Linea(NamedTuple):
    descripcion: str
    unidad: str
    cantidad: float
    pu: float
    total: float


def _neto(lineas: Sequence[Linea]) -> float:
    return sum(l.total for l in lineas)


def _guardar(libro: Workbook, ruta: Path) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    libro.save(ruta)


def _condiciones(oferente: dict) -> list[list[object]]:
    """Filas de notas bajo la tabla (columna A, fuera de la descripción): condiciones comerciales.
    No traen cifras en las columnas de la tabla, así que la lectura de precios las ignora."""
    notas = oferente.get("condiciones", ())
    return [[], ["Condiciones comerciales"], *([n] for n in notas)] if notas else []


def _con_notas(hoja, oferente: dict) -> None:  # noqa: ANN001 - hoja de openpyxl
    for fila in _condiciones(oferente):
        hoja.append(fila)


def limpia(ruta: Path, oferente: dict, lineas: Sequence[Linea]) -> None:
    """Sanitaria Cordillera: Excel limpio, encabezado en la fila 1 y total neto al final."""
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Cotización"
    hoja.append(["Item", "Descripción", "Unidad", "Cantidad", "P. Unitario", "Total"])
    for i, l in enumerate(lineas, start=1):
        hoja.append([i, l.descripcion, l.unidad, l.cantidad, l.pu, l.total])
    hoja.append([None, "Total neto", None, None, None, _neto(lineas)])
    _con_notas(hoja, oferente)
    _guardar(libro, ruta)


def con_titulos(ruta: Path, oferente: dict, lineas: Sequence[Linea]) -> None:
    """Redes del Pacífico: filas de título, otros nombres de columna y secciones en mayúscula."""
    libro = Workbook()
    hoja = libro.active
    numero, especialidad = oferente.get("numero", "0412"), oferente.get("especialidad", ESPECIALIDAD)
    hoja.title = f"COT {numero}"
    hoja.append([oferente.get("razon_social", "REDES DEL PACÍFICO LTDA.")])
    hoja.append([f"Cotización N° {numero} · {especialidad}"])
    hoja.append([f"Obra: {oferente.get('obra', OBRA)}", None, None,
                 oferente.get("validez", "Validez: 30 días")])
    hoja.append([])
    hoja.append(["N°", "Partida", "Und.", "Cant.", "Precio Unit. $", "Valor Total $"])
    hoja.append([None, especialidad.upper()])
    for i, l in enumerate(lineas, start=1):
        hoja.append([i, l.descripcion, l.unidad, l.cantidad, l.pu, l.total])
    hoja.append([None, "TOTAL", None, None, None, _neto(lineas)])
    _con_notas(hoja, oferente)
    _guardar(libro, ruta)


def _cl(valor: float, decimales: int = 0) -> str:
    """12892890 → '12.892.890'; con decimales, '1.234,50'."""
    texto = f"{valor:,.{decimales}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def csv_chileno(ruta: Path, oferente: dict, lineas: Sequence[Linea]) -> None:
    """Hidro Norte: CSV con `;` y números a la chilena (puntos de miles, coma decimal)."""
    filas = [f"{oferente.get('razon_social', 'Hidro Norte SpA')};"
             f"Presupuesto N° {oferente.get('numero', '2291')};;;",
             "Descripcion;Unid;Cantidad;P.U.;Total"]
    filas += [f"{l.descripcion};{l.unidad};{_cl(l.cantidad)};{_cl(l.pu, 2)};{_cl(l.total)}"
              for l in lineas]
    filas.append(f"TOTAL NETO;;;;{_cl(_neto(lineas))}")
    filas += [";".join(str(c) for c in f) for f in _condiciones(oferente)]
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text("\n".join(filas) + "\n", encoding="utf-8")


def con_recargos(ruta: Path, oferente: dict, lineas: Sequence[Linea]) -> None:
    """Instala Sur: costo directo, gastos generales, utilidades, neto, IVA y total."""
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Presupuesto"
    hoja.append([oferente.get("razon_social", "INSTALA SUR SpA")])
    hoja.append([f"Presupuesto {oferente.get('especialidad', ESPECIALIDAD).lower()} · "
                 f"{oferente.get('obra', OBRA)}"])
    hoja.append([])
    hoja.append(["Ítem", "Designación", "Ud", "Cantidad", "Precio unitario", "Importe"])
    for i, l in enumerate(lineas, start=1):
        hoja.append([f"2.{i}", l.descripcion, l.unidad, l.cantidad, l.pu, l.total])
    directo = _neto(lineas)
    gg, utilidad = round(directo * GG_PCT), round(directo * UTILIDAD_PCT)
    neto = directo + gg + utilidad
    iva = round(neto * IVA_PCT)
    for texto, valor in (("Costo directo", directo), ("Gastos generales 8%", gg),
                         ("Utilidades 7%", utilidad), ("Total neto", neto),
                         ("IVA 19%", iva), ("Total", neto + iva)):
        hoja.append([None, texto, None, None, None, valor])
    _con_notas(hoja, oferente)
    _guardar(libro, ruta)


def por_secciones(ruta: Path, oferente: dict, lineas: Sequence[Linea]) -> None:
    """Aqua Montaje: hoja de resumen sin tabla y hoja de detalle con subtotales por sección."""
    libro = Workbook()
    resumen = libro.active
    resumen.title = "Resumen"
    resumen.append([oferente.get("razon_social", "Aqua Montaje Ltda."), "Presupuesto v2"])
    resumen.append(["Total neto ofertado", _neto(lineas)])
    _con_notas(resumen, oferente)
    hoja = libro.create_sheet("Detalle")
    hoja.append(["Código interno", "Detalle", "Unid", "Cant.", "Valor unitario", "Valor total"])
    mitad = len(lineas) // 2
    secciones = oferente.get("secciones", ("REDES Y MOVIMIENTO DE TIERRAS", "TERMINACIONES Y PRUEBAS"))
    for nombre, grupo in zip(secciones, (lineas[:mitad], lineas[mitad:])):
        hoja.append([None, nombre])
        for i, l in enumerate(grupo, start=1):
            hoja.append([f"AM-{i:02d}", l.descripcion, l.unidad, l.cantidad, l.pu, l.total])
        hoja.append([None, f"Subtotal {nombre.lower()}", None, None, None, _neto(grupo)])
    hoja.append([None, "Total neto", None, None, None, _neto(lineas)])
    _guardar(libro, ruta)


def limpia_con_iva(ruta: Path, oferente: dict, lineas: Sequence[Linea]) -> None:
    """Faradio (Alto Maule): como `limpia`, pero los precios vienen con IVA incluido y al final
    el desglose neto, IVA y total. Mismos montos netos: el motor divide por 1,19."""
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Cotización"
    hoja.append(["Item", "Descripción", "Unidad", "Cantidad", "P. Unitario (IVA incl.)",
                 "Total (IVA incl.)"])
    for i, l in enumerate(lineas, start=1):
        hoja.append([i, l.descripcion, l.unidad, l.cantidad, round(l.pu * (1 + IVA_PCT), 2),
                     round(l.total * (1 + IVA_PCT), 2)])
    neto = _neto(lineas)
    iva = round(neto * IVA_PCT, 2)
    for texto, valor in (("Total neto", neto), ("IVA 19%", iva), ("Total", round(neto + iva, 2))):
        hoja.append([None, texto, None, None, None, valor])
    _con_notas(hoja, oferente)
    _guardar(libro, ruta)


def por_secciones_uf(ruta: Path, oferente: dict, lineas: Sequence[Linea]) -> None:
    """Ampere (Alto Maule): como `por_secciones`, pero en UF (con la UF de `uf_clp`).
    Mismos montos netos: el motor los pasa a pesos con la UF del día de recepción."""
    uf = oferente["uf_clp"]
    en_uf = [Linea(l.descripcion, l.unidad, l.cantidad, round(l.pu / uf, 8),
                   round(l.total / uf, 8)) for l in lineas]
    libro = Workbook()
    resumen = libro.active
    resumen.title = "Resumen"
    resumen.append([oferente.get("razon_social", "Aqua Montaje Ltda."), "Presupuesto v2",
                    "Valores netos expresados en UF"])
    resumen.append(["Total neto ofertado (UF)", round(_neto(en_uf), 8)])
    _con_notas(resumen, oferente)
    hoja = libro.create_sheet("Detalle")
    hoja.append(["Código interno", "Detalle", "Unid", "Cant.", "Valor unitario UF",
                 "Valor total UF"])
    mitad = len(en_uf) // 2
    for nombre, grupo in zip(oferente["secciones"], (en_uf[:mitad], en_uf[mitad:])):
        hoja.append([None, nombre])
        for i, l in enumerate(grupo, start=1):
            hoja.append([f"AM-{i:02d}", l.descripcion, l.unidad, l.cantidad, l.pu, l.total])
        hoja.append([None, f"Subtotal {nombre.lower()}", None, None, None,
                     round(_neto(grupo), 8)])
    hoja.append([None, "Total neto", None, None, None, round(_neto(en_uf), 8)])
    for fila in hoja.iter_rows(min_row=2, min_col=5, max_col=6):
        for celda in fila:
            celda.number_format = "#,##0.0000"
    _guardar(libro, ruta)


def escribir_itemizado(ruta: Path, partidas: Sequence[tuple], obra: str = OBRA,
                       especialidad: str = ESPECIALIDAD,
                       sin_codigo: frozenset[str] = SIN_CODIGO) -> None:
    """Itemizado del estudio: código (opcional, dos van sin código), partida, unidad, cantidad."""
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Itemizado"
    hoja.append([f"Itemizado del estudio · {obra} · {especialidad}"])
    hoja.append(["Código", "Partida", "Unidad", "Cantidad"])
    for codigo, nombre, unidad, cantidad, *_ in partidas:
        hoja.append([None if codigo in sin_codigo else codigo, nombre, unidad, cantidad])
    _guardar(libro, ruta)


ESCRITORES: dict[str, Callable[[Path, dict, Sequence[Linea]], None]] = {
    "SC": limpia, "RDP": con_titulos, "HN": csv_chileno, "IS": con_recargos, "AM": por_secciones,
}
FORMATOS: dict[str, Callable[[Path, dict, Sequence[Linea]], None]] = {
    "limpia": limpia, "con_titulos": con_titulos, "csv_chileno": csv_chileno,
    "con_recargos": con_recargos, "por_secciones": por_secciones,
    "limpia_con_iva": limpia_con_iva, "por_secciones_uf": por_secciones_uf,
}


def escritor_de(oferente: dict) -> Callable[[Path, dict, Sequence[Linea]], None]:
    """El formato que pide el oferente (`formato`) o, en la demo de sanitarias, el de su clave."""
    return FORMATOS[oferente["formato"]] if "formato" in oferente else ESCRITORES[oferente["clave"]]
