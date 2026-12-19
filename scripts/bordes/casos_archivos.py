"""Archivos difíciles: PDF escaneado, tablas partidas, Excel protegido, celdas combinadas,
varias hojas, .xls, codificaciones y separadores de CSV, vacíos, extensiones equivocadas, JPG
y ZIP. El contenido de precios es la oferta limpia de la licitación base."""

from __future__ import annotations

import io
import os
import random
import zipfile
from pathlib import Path

from kit_pruebas.escritura import FECHA_FIJA, chileno
from PIL import Image, ImageDraw

from bordes.base import (ENCABEZADO, NOTAS_BASE, OFERENTE, PIE, cierre, celdas, escribir_csv,
                         escribir_xlsx, filas_base, hoja, membrete, neto, pdf_nuevo, tabla_pdf)
from bordes.caso import OK, RECHAZO, Json, caso, subir

G = "archivos"
OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"


def _imagen_cotizacion() -> Image.Image:
    """Una «foto» de la cotización: texto dibujado, sin capa de texto."""
    img = Image.new("RGB", (1240, 1754), "white")
    dibujo = ImageDraw.Draw(img)
    y = 60
    for linea in [OFERENTE.nombre.upper(), f"RUT {OFERENTE.rut}", "", "  ".join(ENCABEZADO)]:
        dibujo.text((60, y), linea, fill="black")
        y += 28
    for f in filas_base():
        dibujo.text((60, y), f"{f.item}  {f.texto[:60]}  {f.unidad}  {chileno(f.cantidad, 2)}  "
                             f"{chileno(f.pu)}  {chileno(f.total)}", fill="black")
        y += 24
    return img


def _pdf_escaneado(ruta: Path) -> None:
    buffer = io.BytesIO()
    _imagen_cotizacion().save(buffer, "PNG")
    pdf = pdf_nuevo()
    pdf.add_page()
    pdf.image(buffer, x=0, y=0, w=210)
    pdf.output(str(ruta))


def _pdf_tres_paginas(ruta: Path) -> None:
    """Tabla partida en tres páginas: encabezado en la 1 y la 2, sin encabezado en la 3."""
    filas = [tuple(str(c) for c in celdas(f, texto=True)) for f in filas_base()]
    total = [tuple("" if c is None else (chileno(c) if isinstance(c, float) else str(c))
                   for c in fila) for fila in cierre(filas_base())]
    pdf = pdf_nuevo()
    for i, trozo in enumerate((filas[:7], filas[7:13], filas[13:] + total)):
        pdf.add_page()
        if i == 0:
            pdf.set_font("Helvetica", "B", 12)
            pdf.cell(0, 7, f"{OFERENTE.nombre.upper()} · COTIZACIÓN BRD-002",
                     new_x="LMARGIN", new_y="NEXT")
        tabla_pdf(pdf, ([ENCABEZADO] if i < 2 else []) + trozo)
    pdf.set_font("Helvetica", "", 8.5)
    for nota in NOTAS_BASE:
        pdf.cell(0, 4.5, f"- {nota}", new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(ruta))


def _combinadas(ruta: Path) -> None:
    filas = filas_base()
    arriba = [[OFERENTE.nombre.upper()], [f"RUT {OFERENTE.rut}"], ["Cotización N° BRD-003"],
              ["Obra: Edificio Mirador Los Aromos (ficticio)"], [],
              [None, None, None, None, "Precio", None],
              ["Ítem", "Descripción", "Unidad", "Cantidad", "Unitario", "Total"]]
    cuerpo = [celdas(f) for f in filas]
    escribir_xlsx(ruta, [("Cotización", [*arriba, *cuerpo, *cierre(filas)])],
                  combinar=[(0, "A1:F1"), (0, "A2:F2"), (0, "A3:F3"), (0, "A4:F4"),
                            (0, "E6:F6")])


def _varias_hojas(ruta: Path) -> None:
    filas = filas_base()
    portada = [["PROPUESTA TÉCNICO-ECONÓMICA"], [OFERENTE.nombre], [],
               ["Índice: 1. Portada · 2. Resumen · 3. Detalle de precios"]]
    resumen = [*membrete(), ["Concepto", "Monto $"], ["Obras de terminaciones",
               round(sum(f.total or 0 for f in filas))], ["Plazo", "14 meses"]]
    escribir_xlsx(ruta, [("Portada", portada), ("Resumen", resumen),
                         ("Detalle", hoja(filas))])


def _protegido(ruta: Path, plano: Path) -> str:
    """Excel con contraseña «borde» (msoffcrypto-tool). Sin la librería, si el archivo ya
    existe se deja; si no, un contenedor OLE mínimo (lo que el backend ve igual)."""
    try:
        from msoffcrypto.format.ooxml import OOXMLFile  # noqa: PLC0415 - opcional
    except ImportError:
        if not ruta.exists():
            ruta.write_bytes(OLE + b"\x00" * 504 + "EncryptedPackage".encode("utf-16-le"))
        return "sin msoffcrypto: se conserva el archivo"
    rng = random.Random(f"protegido-{FECHA_FIJA}")
    original = os.urandom
    os.urandom = lambda n: bytes(rng.getrandbits(8) for _ in range(n))  # salt reproducible
    try:
        salida = io.BytesIO()
        with plano.open("rb") as f:
            oficina = OOXMLFile(f)
            oficina.encrypt("borde", salida)
    finally:
        os.urandom = original
    ruta.write_bytes(salida.getvalue())
    return "ok"


def _xls(ruta: Path) -> None:
    """Excel 97-2003 real si está xlwt; si no, se conserva el que haya (o un OLE mínimo)."""
    try:
        import xlwt  # noqa: PLC0415 - opcional: uv run --with xlwt
    except ImportError:
        if not ruta.exists():
            ruta.write_bytes(OLE + b"\x00" * 504)
        return
    libro = xlwt.Workbook()
    h = libro.add_sheet("Cotizacion")
    for i, fila in enumerate(hoja(filas_base())):
        for j, valor in enumerate(fila):
            if valor is not None:
                h.write(i, j, valor)
    libro.save(str(ruta))


def _csvs(dir_: Path) -> None:
    filas = hoja(filas_base(), texto=True)
    escribir_csv(dir_ / "latin1.csv", filas, ";", "latin-1")
    escribir_csv(dir_ / "bom.csv", filas, ";", "utf-8-sig")
    escribir_csv(dir_ / "coma-decimal-puntoycoma.csv", filas, ";")
    us = [[f.item, f.texto, f.unidad, f"{f.cantidad:.2f}", f"{f.pu:.2f}", f"{f.total:.2f}"]
          for f in filas_base()]
    escribir_csv(dir_ / "punto-decimal-coma.csv", [list(ENCABEZADO), *us], ",")
    escribir_csv(dir_ / "solo-encabezado.csv", [list(ENCABEZADO)], ";")
    escribir_csv(dir_ / "filas-de-distinto-ancho.csv", filas, ";", parejo=False)


def _binarios(dir_: Path) -> None:
    (dir_ / "vacio.xlsx").write_bytes(b"")
    (dir_ / "vacio.csv").write_bytes(b"")
    pdf = pdf_nuevo()
    pdf.add_page()
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, f"{PIE} PDF renombrado a .xlsx")
    pdf.output(str(dir_ / "pdf-renombrado.xlsx"))
    img = _imagen_cotizacion()
    img.save(dir_ / "foto-cotizacion.jpg", "JPEG", quality=70)
    limpio = (dir_ / "_oferta.xlsx").read_bytes()
    for nombre in ("cotizacion.zip", "zip-renombrado.xlsx"):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as z:
            z.writestr(zipfile.ZipInfo("cotizacion.xlsx", FECHA_FIJA.timetuple()[:6]), limpio)
        (dir_ / nombre).write_bytes(buffer.getvalue())


def _escribir(dir_: Path) -> None:
    dir_.mkdir(parents=True, exist_ok=True)
    escribir_xlsx(dir_ / "_oferta.xlsx", [("Cotización", hoja(filas_base()))])
    _pdf_escaneado(dir_ / "pdf-escaneado.pdf")
    _pdf_tres_paginas(dir_ / "pdf-tabla-en-tres-paginas.pdf")
    _protegido(dir_ / "excel-con-contrasena.xlsx", dir_ / "_oferta.xlsx")
    _combinadas(dir_ / "excel-combinadas-encabezado-fila-7.xlsx")
    _varias_hojas(dir_ / "excel-buena-en-tercera-hoja.xlsx")
    _xls(dir_ / "excel-antiguo.xls")
    _csvs(dir_)
    _binarios(dir_)
    (dir_ / "_oferta.xlsx").unlink()


def _leible(id_: str, titulo: str, archivo: str, deberia: str, extra: Json | None = None) -> Json:
    return caso(id_, G, titulo, deberia, [subir(f"{G}/{archivo}", {
        "status": OK, "partidas_leidas": 19, "sin_hallazgos_tipo": ["codigo_dudoso"],
        **(extra or {})})])


def _rechazo(id_: str, titulo: str, archivo: str, deberia: str, contiene: list[str],
             status: list[int] | None = None) -> Json:
    return caso(id_, G, titulo, deberia, [subir(f"{G}/{archivo}", {
        "status": status or RECHAZO, "detalle_contiene": contiene})])


def generar(raiz: Path) -> list[Json]:
    _escribir(raiz / G)
    return [
        _rechazo("pdf-escaneado", "PDF escaneado (solo imagen, sin texto)", "pdf-escaneado.pdf",
                 "Sin modelo no hay cómo leerlo: 422 que pide el Excel o un PDF con texto.",
                 ["Excel"], [422]),
        _leible("pdf-tabla-en-tres-paginas", "PDF de 3 páginas con la tabla partida",
                "pdf-tabla-en-tres-paginas.pdf",
                "Se leen las 19 partidas aunque la tabla siga en otras páginas (la 3 sin "
                "encabezado)."),
        _rechazo("excel-con-contrasena", "Excel protegido con contraseña",
                 "excel-con-contrasena.xlsx",
                 "400 que diga que el Excel tiene contraseña y hay que quitarla.",
                 ["contraseña"], [400]),
        _leible("excel-combinadas-encabezado-fila-7",
                "Excel con celdas combinadas y encabezado de dos niveles en la fila 7",
                "excel-combinadas-encabezado-fila-7.xlsx",
                "Encuentra el encabezado en la fila 7 («Precio» combinado sobre Unitario y "
                "Total) y lee las 19 partidas."),
        _leible("excel-buena-en-tercera-hoja", "Excel de 3 hojas: la tabla está en la tercera",
                "excel-buena-en-tercera-hoja.xlsx",
                "Ignora Portada y Resumen y lee la hoja Detalle."),
        _rechazo("excel-antiguo-xls", "Excel 97-2003 (.xls)", "excel-antiguo.xls",
                 "400 en español que pida guardarlo como .xlsx.", ["xls"], [400]),
        _leible("csv-latin1", "CSV en latin-1 (Excel de Windows)", "latin1.csv",
                "Se lee igual que en UTF-8: tildes bien, sin códigos dudosos."),
        _leible("csv-bom", "CSV UTF-8 con BOM", "bom.csv", "El BOM no rompe el encabezado."),
        _leible("csv-coma-decimal", "CSV con «;» y coma decimal (1.234,56)",
                "coma-decimal-puntoycoma.csv", "Formato chileno: se lee entero."),
        _leible("csv-punto-decimal", "CSV con «,» y punto decimal (1234.56)",
                "punto-decimal-coma.csv",
                "Formato de EE. UU.: «8970.00» son ocho mil novecientos setenta, no 897.000.",
                {"neto_clp": round(neto(filas_base()))}),
        _leible("csv-filas-de-distinto-ancho", "CSV sin relleno: el membrete tiene 1 columna "
                "y la tabla 6 (como lo exportan otras herramientas)",
                "filas-de-distinto-ancho.csv", "Se detecta el «;» igual y se lee entero."),
        _rechazo("csv-solo-encabezado", "CSV con el encabezado y sin filas",
                 "solo-encabezado.csv", "422: no hay tabla de precios.", ["tabla"], [422]),
        _rechazo("archivo-vacio-xlsx", "Archivo .xlsx de 0 bytes", "vacio.xlsx",
                 "400 «El archivo viene vacío».", ["vacío"], [400]),
        _rechazo("archivo-vacio-csv", "Archivo .csv de 0 bytes", "vacio.csv",
                 "400 «El archivo viene vacío».", ["vacío"], [400]),
        _rechazo("pdf-renombrado-xlsx", "PDF renombrado a .xlsx", "pdf-renombrado.xlsx",
                 "400 que diga que el contenido no es Excel.", ["Excel"], [400]),
        _rechazo("foto-jpg", "Foto JPG de una cotización", "foto-cotizacion.jpg",
                 "400 «Formato no admitido (.jpg)».", ["Formato no admitido"], [400]),
        _rechazo("zip", "ZIP con la cotización adentro", "cotizacion.zip",
                 "400 «Formato no admitido (.zip)».", ["Formato no admitido"], [400]),
        _rechazo("zip-renombrado-xlsx", "ZIP (con un xlsx adentro) renombrado a .xlsx",
                 "zip-renombrado.xlsx", "400: es un zip pero no un Excel.", ["Excel"], [400]),
    ]
