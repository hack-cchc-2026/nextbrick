"""Genera la obra de demo REAL «Lota PMU-E 807» en `estudio/ejemplos/obra-lota/`.

    uv run python scripts/generar_obra_lota.py

Fuente: `estudio/datos/publicos/licitaciones/lota-pmu-2026/` (datos abiertos de ChileCompra).
Toma la licitación 3017-14-LE26 (I. Municipalidad de Lota, materiales del proyecto 807 PMU-E) y
escribe, con las filas reales y sin tocar ningún número:
  - `correo-demo/itemizado-lota.xlsx`: las 69 líneas pedidas (ítem, descripción, unidad y
    cantidad de la ficha);
  - una cotización por oferente (6), con sus precios unitarios y cantidades ofertadas reales,
    alternando xlsx y csv. Sin PDF a propósito: en una licitación nueva por correo
    (`[NB:nueva]`) el oferente de un PDF sale del remitente (no hay invitados con que
    reconocerlo por el nombre del archivo) y dos PDF se juntarían en una sola oferta. Lo nuestro es el formato: membrete, columnas, el cierre
    (neto, IVA 19 %, total, calculados de las líneas) y el pie.
Determinista: sin red, sin modelo.
"""

from __future__ import annotations

import csv
import sys
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))

from kit_pruebas import escritura, escritura_pdf  # noqa: E402
from kit_pruebas.modelo import Oferta  # noqa: E402
from kit_pruebas.planillas import IVA, Fila  # noqa: E402

FUENTE = (RAIZ / "estudio" / "datos" / "publicos" / "licitaciones" / "lota-pmu-2026"
          / "lota-pmu-2026_27-licitaciones_ofertas-por-linea.csv")
CARPETA = RAIZ / "estudio" / "ejemplos" / "obra-lota"
CORREO = CARPETA / "correo-demo"
LICITACION = "3017-14-LE26"
FICHA = f"https://www.mercadopublico.cl/fichaLicitacion.html?idLicitacion={LICITACION}"
PIE = (f"Reconstruido de datos abiertos de ChileCompra ({LICITACION}, I. Municipalidad de "
       "Lota). Oferente, líneas, cantidades y precios reales; el formato es de NextBrick.")
ESTADOS_VALIDOS = ("Aceptada", "Rechazada")
# Descripciones EDITADAS POR NOSOTROS (como las escribiría un proveedor) para que Uni tenga qué
# leer: la fuente solo trae el texto de la ficha. Cantidades y precios quedan reales.
# (oferente de la fuente, ítem) -> descripción editada.
EDITADAS = {
    ("PROAC SPA", 61): "Huincha de medir Stanley 8 m",
    ("MULTIFER", 18): "Trapo industrial (wipe) simunizado",
    ("OSAN", 26): "Respirador desechable KN95 caja x50",
}
NOTA_EDITADAS = "Descripciones editadas por NextBrick en los ítems {items}; cantidades y precios reales."
# (clave, archivo, formato) en el orden en que se adjuntan; el oferente sale de la fuente.
ARCHIVOS = {
    "MOSIL LIMITADA": ("A", "cot-a-mosil.xlsx", "xlsx-estandar"),
    "PROAC SPA": ("B", "cot-b-proac.csv", "csv-puntoycoma"),
    "OSAN": ("C", "cot-c-osan.xlsx", "xlsx-estandar"),
    "TRANSPORTES LOGISTICOS CONCEPCION LIMITADA": ("D", "cot-d-transportes-concepcion.xlsx",
                                                   "xlsx-estandar"),
    "MULTIFER": ("E", "cot-e-multifer.csv", "csv-puntoycoma"),
    "COMERCIALIZADORA NUEVO DIA": ("F", "cot-f-nuevo-dia.csv", "csv-puntoycoma"),
}


def _num(texto: str) -> float:
    return float(str(texto).replace(",", "."))


def filas_validas() -> list[dict[str, str]]:
    """Filas de la licitación sin las que el CSV de origen trae corridas (estado o razón social
    con texto de otra columna)."""
    with FUENTE.open(encoding="utf-8") as f:
        filas = [r for r in csv.DictReader(f) if r["CodigoExterno"] == LICITACION]
    return [r for r in filas if r["Estado Oferta"] in ESTADOS_VALIDOS
            and "PROYECTO" not in r["RazonSocialProveedor"]]


def lineas_pedidas(filas: list[dict[str, str]]) -> list[dict[str, str]]:
    por_item: dict[int, dict[str, str]] = {}
    for r in filas:
        por_item.setdefault(int(r["Correlativo"]), r)
    return [por_item[k] for k in sorted(por_item)]


def ofertas_por_oferente(filas: list[dict[str, str]]
                         ) -> tuple[dict[str, list[dict[str, str]]], list[str]]:
    """Una fila por (oferente, ítem): si el oferente repite el ítem se usa la primera fila de la
    fuente y se anota la repetida."""
    por: dict[str, dict[int, dict[str, str]]] = defaultdict(dict)
    repetidas: list[str] = []
    for r in filas:
        item = int(r["Correlativo"])
        if item in por[r["NombreProveedor"]]:
            primera = por[r["NombreProveedor"]][item]
            repetidas.append(f"{r['NombreProveedor']} ítem {item}: se usa P.U. "
                             f"{primera['MontoUnitarioOferta']} y no {r['MontoUnitarioOferta']}")
            continue
        por[r["NombreProveedor"]][item] = r
    return {o: [d[k] for k in sorted(d)] for o, d in por.items()}, repetidas


def historico_proveedores(oferentes: dict[str, list[dict[str, str]]]) -> list[list[object]]:
    """Adjudicaciones de los 6 oferentes en las OTRAS licitaciones de Lota (misma campaña PMU,
    marzo-abril 2026), sacadas de la fuente. Una fila por licitación ganada (al menos una línea
    «Seleccionada»). `readjudicada = sí` si ganó la original y Lota la readjudicó a otro en la
    versión «-R1». No hay datos de aumento ni de atraso: esas columnas no van."""
    with FUENTE.open(encoding="utf-8") as f:
        todas = [r for r in csv.DictReader(f) if r["CodigoExterno"] != LICITACION
                 and r["Estado Oferta"] in ESTADOS_VALIDOS
                 and "PROYECTO" not in r["RazonSocialProveedor"]]
    ruts = {filas[0]["RutProveedor"]: filas[0]["RazonSocialProveedor"].strip()
            for filas in oferentes.values()}
    ganadas: dict[str, set[str]] = defaultdict(set)
    nombres: dict[str, str] = {}
    for r in todas:
        nombres[r["CodigoExterno"]] = r["Nombre"].strip()
        if r["Oferta seleccionada"] == "Seleccionada":
            ganadas[r["CodigoExterno"]].add(r["RutProveedor"])
    filas = [["rut", "razon_social", "obra", "readjudicada"]]
    for codigo in sorted(ganadas, key=lambda c: (int(c.split("-")[1]), c)):
        r1 = next((c for c in ganadas if c != codigo and c.startswith(codigo.rsplit("-", 1)[0] + "-R1")), None)
        for rut in sorted(ganadas[codigo] & ruts.keys()):
            readj = "-R1" not in codigo and r1 is not None and rut not in ganadas[r1]
            filas.append([rut, ruts[rut], f"Lota {codigo} · {nombres[codigo][:60]}",
                          "sí" if readj else "no"])
    return filas


def itemizado(pedidas: list[dict[str, str]]) -> Path:
    filas = [[f"Itemizado · Compra de materiales proyecto 807 PMU-E · {LICITACION} "
              "(I. Municipalidad de Lota, datos abiertos ChileCompra)"],
             ["Ítem", "Descripción", "Unidad", "Cantidad"],
             *([int(r["Correlativo"]), r["Descripcion linea Adquisicion"].strip(),
                r["UnidadMedida"], _num(r["Cantidad"])] for r in pedidas)]
    return escritura.escribir_xlsx(CORREO / "itemizado-lota.xlsx", [("Itemizado", filas)])


def _membrete(fecha: str):
    def membrete(of: Oferta, numero: str) -> list[list[object]]:
        return [[of.razon_social.upper() if hasattr(of, "razon_social") else of.oferente.upper()],
                [f"RUT {of.rut} · {of.contacto}"],
                [f"Oferta {numero} · Fecha de cierre: {fecha}"], []]
    return membrete


def cotizacion(nombre: str, filas: list[dict[str, str]]) -> dict:
    clave, archivo, formato = ARCHIVOS[nombre]
    r0 = filas[0]
    of = Oferta(clave=clave, archivo=archivo, oferente=r0["RazonSocialProveedor"].strip(),
                rut=r0["RutProveedor"], contacto=f"oferta en Mercado Público {LICITACION}",
                formato=formato, que_tiene="", notas=("Valores netos, más IVA.",))
    editados = {int(r["Correlativo"]): EDITADAS[(nombre, int(r["Correlativo"]))]
                for r in filas if (nombre, int(r["Correlativo"])) in EDITADAS}
    if editados:
        of = replace(of, notas=(*of.notas, NOTA_EDITADAS.format(
            items=", ".join(str(i) for i in sorted(editados)))))
    lineas = tuple(Fila(texto=editados.get(int(r["Correlativo"]),
                                           r["Descripcion linea Adquisicion"].strip()),
                        total=round(_num(r["Cantidad Ofertada"]) * _num(r["MontoUnitarioOferta"])),
                        item=r["Correlativo"], unidad=r["UnidadMedida"],
                        cantidad=_num(r["Cantidad Ofertada"]),
                        pu=_num(r["MontoUnitarioOferta"])) for r in filas)
    neto = sum(f.total for f in lineas)
    iva = round(neto * IVA)
    cierre = (Fila("Total neto", neto, es_linea=False), Fila("IVA 19%", iva, es_linea=False),
              Fila("Total", neto + iva, es_linea=False))
    numero = f"{LICITACION}-{clave}"
    ruta = CORREO / archivo
    if formato == "pdf":
        escritura_pdf.cotizacion_pdf(ruta, of, lineas, cierre, numero)
    elif formato.startswith("csv"):
        escritura.cotizacion_csv(ruta, of, lineas, cierre, numero)
    else:
        escritura.cotizacion_xlsx(ruta, of, lineas, cierre, numero)
    return {"clave": clave, "archivo": archivo, "oferente": of.oferente, "rut": of.rut,
            "formato": formato, "lineas": len(lineas), "neto_clp": neto,
            "descripciones_editadas": sorted(editados)}


def generar() -> list[dict]:
    escritura.PIE = escritura_pdf.PIE = PIE
    CORREO.mkdir(parents=True, exist_ok=True)
    for viejo in CORREO.glob("cot-*"):
        viejo.unlink()
    filas = filas_validas()
    escritura.membrete = _membrete(filas[0]["FechaCierre"][8:10] + "-"
                                   + filas[0]["FechaCierre"][5:7] + "-"
                                   + filas[0]["FechaCierre"][:4])
    pedidas = lineas_pedidas(filas)
    itemizado(pedidas)
    por, repetidas = ofertas_por_oferente(filas)
    for r in repetidas:
        print(f"  repetida: {r}")
    escritura.escribir_csv(CARPETA / "historico-proveedores.csv", historico_proveedores(por), ";")
    return [cotizacion(n, por[n]) for n in ARCHIVOS]


if __name__ == "__main__":
    for c in generar():
        print(c)
    print(f"Escrito en {CORREO}")
