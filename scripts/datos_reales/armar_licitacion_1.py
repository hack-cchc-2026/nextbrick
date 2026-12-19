"""Arma una carpeta de `estudio/ejemplos/reales/<id>/` desde las filas de datos abiertos de
ChileCompra (salida de `extraer_licitaciones.py`).

Genera, sin tocar las cifras:
- `fuente-datos-abiertos.csv`: las filas originales, con los oferentes persona natural anonimizados;
- `itemizado.csv`: las líneas que publicó el mandante (código propio `NB-RL-L<n>-<línea>`: formato del catálogo, «RL» = real);
- `catalogo.csv`: las mismas partidas para importarlas al catálogo antes de crear la licitación;
- `cot-<k>-<slug>.xlsx|csv`: la oferta de cada oferente, línea por línea, tal como quedó en
  Mercado Público (P.U., cantidad ofertada, total y la descripción que escribió el oferente);
- `fuente.json` (parcial: lo completa quien arma el LEEME con URLs y fechas).

No hay presupuesto por partida en los datos abiertos (solo el monto estimado total), así que no
se genera `presupuesto.csv`.

Uso: python -I armar_licitacion_1.py CARPETA_EXTRAIDA CARPETA_SALIDA NUMERO ESPECIALIDAD [RUTS_PERSONA]

RUTS_PERSONA: archivo (fuera del repo) con RUT de empresas cuya razón social es nombre de
persona; se anonimizan como «Empresa individual N», igual que las EIRL. Los RUT bajo 50 millones
se anonimizan siempre como «Oferente persona natural N».
"""
import csv
import json
import re
import sys
import unicodedata
from datetime import date
from pathlib import Path

csv.field_size_limit(10**9)

UNIDADES = {"unidad": "un", "global": "gl", "metro cuadrado": "m2", "metro lineal": "ml",
            "metro": "m", "metro cubico": "m3", "metro cúbico": "m3", "kilogramo": "kg"}
REGIONES = {"arica": "15", "tarapac": "01", "antofagasta": "02", "atacama": "03", "coquimbo": "04",
            "valpara": "05", "metropolitana": "13", "higgins": "06", "maule": "07", "ñuble": "16",
            "biob": "08", "araucan": "09", "los ríos": "14", "los lagos": "10", "aysén": "11",
            "magallanes": "12"}
UMBRAL_RUT_PERSONA = 50_000_000
COLUMNAS_PERSONA = ("RutProveedor", "NombreProveedor", "RazonSocialProveedor", "CodigoProveedor",
                    "CodigoSucursalProveedor")
URL_FICHA = "https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion={}"
URL_MASIVO = "https://transparenciachc.blob.core.windows.net/lic-da/{}.zip"


def rut_numero(rut: str) -> int:
    cuerpo = re.sub(r"[^0-9kK-]", "", rut).split("-")[0]
    return int(cuerpo) if cuerpo.isdigit() else 0


def es_persona_natural(rut: str) -> bool:
    return 0 < rut_numero(rut) < UMBRAL_RUT_PERSONA


def a_numero(texto: str) -> float | None:
    t = (texto or "").strip().replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def limpio(texto: str, maximo: int = 220) -> str:
    t = re.sub(r"\s+", " ", texto or "").strip().replace(";", ",")
    return t if len(t) <= maximo else t[: maximo - 1].rstrip() + "…"


def slug(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:28] or "oferente"


def unidad(texto: str) -> tuple[str, str]:
    """Devuelve (unidad NextBrick, unidad original si no tenía equivalente)."""
    t = (texto or "").strip().lower()
    return (UNIDADES[t], "") if t in UNIDADES else ("un", texto.strip())


def region(texto: str) -> str:
    t = (texto or "").lower()
    return next((c for k, c in REGIONES.items() if k in t), "13")


def leer(carpeta: Path) -> list[dict]:
    with open(carpeta / "fuente-datos-abiertos.csv", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter=";"))


PATRON_EMPRESA_INDIVIDUAL = re.compile(
    r"E\.?\s?I\.?\s?R\.?\s?L|EMPRESA INDIVIDUAL|RESPONSABILIDAD LIMITADA|\bE\.I\.?$", re.IGNORECASE)


def leer_ruts(ruta: str | None) -> set[str]:
    """RUT de empresas con nombre de persona, decididos a mano (archivo fuera del repo)."""
    if not ruta:
        return set()
    lineas_rut = Path(ruta).read_text(encoding="utf-8").splitlines()
    return {normalizar_rut(l) for l in lineas_rut if l.strip() and not l.startswith("#")}


def normalizar_rut(rut: str) -> str:
    return re.sub(r"[^0-9K]", "", rut.upper())


def clase_oferente(rut: str, razon: str, ruts_persona: set[str]) -> str | None:
    """«persona» (RUT de persona natural), «individual» (EIRL o empresa con nombre de persona) o None."""
    if es_persona_natural(rut):
        return "persona"
    if PATRON_EMPRESA_INDIVIDUAL.search(razon or "") or normalizar_rut(rut) in ruts_persona:
        return "individual"
    return None


TEXTO_BORRADO = "[texto del oferente omitido: oferente anonimizado]"


def anonimizar(filas: list[dict], ruts_persona: set[str]) -> tuple[list[dict], dict[str, str]]:
    alias: dict[str, str] = {}
    cuenta = {"persona": 0, "individual": 0}
    etiqueta = {"persona": "Oferente persona natural", "individual": "Empresa individual"}
    salida = []
    for f in filas:
        rut = f.get("RutProveedor") or ""
        clase = clase_oferente(rut, f.get("RazonSocialProveedor") or f.get("NombreProveedor") or "", ruts_persona)
        if clase:
            if rut not in alias:
                cuenta[clase] += 1
                alias[rut] = f"{etiqueta[clase]} {cuenta[clase]}"
            nombre = alias[rut]
            # el texto libre del oferente suele repetir su nombre con otra grafía: se borra entero
            f = {**f, **{c: "" for c in COLUMNAS_PERSONA}, "RutProveedor": "XX.XXX.XXX-X",
                 "NombreProveedor": nombre, "RazonSocialProveedor": nombre,
                 "DescripcionProveedor": TEXTO_BORRADO, "Nombre de la Oferta": TEXTO_BORRADO}
        else:
            # «NombreProveedor» trae a veces el nombre del usuario que ofertó (una persona)
            f = {**f, "NombreProveedor": f.get("RazonSocialProveedor", "")}
        salida.append(f)
    return salida, alias


def lineas(filas: list[dict]) -> list[dict]:
    vistas: dict[str, dict] = {}
    for f in filas:
        c = f["Correlativo"]
        if c not in vistas:
            un, original = unidad(f["UnidadMedida"])
            desc = limpio(f["Descripcion linea Adquisicion"]) or limpio(f["Nombre linea Adquisicion"])
            vistas[c] = {"linea": c, "descripcion": desc + (f" [{original}]" if original else ""),
                         "unidad": un, "unidad_original": f["UnidadMedida"],
                         "cantidad": a_numero(f["Cantidad"]) or 0}
    return sorted(vistas.values(), key=lambda x: int(x["linea"]) if x["linea"].isdigit() else 0)


def codigo(numero: int, linea: str) -> str:
    return f"NB-RL-L{numero:02d}-{int(linea):03d}"


def escribir_csv(ruta: Path, titulo: str, cabecera: list[str], filas: list[list]) -> None:
    with open(ruta, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        if titulo:
            w.writerow([titulo] + [""] * (len(cabecera) - 1))
        w.writerow(cabecera)
        w.writerows(filas)


def num(x: float) -> str:
    return (f"{x:.4f}".rstrip("0").rstrip(".")).replace(".", ",")


def ofertas(filas: list[dict]) -> dict[str, dict]:
    por_rut: dict[str, dict] = {}
    for f in filas:
        clave = f["RutProveedor"] if f["RutProveedor"] != "XX.XXX.XXX-X" else f["NombreProveedor"]
        if not clave or clave == "NA":
            continue
        o = por_rut.setdefault(clave, {"nombre": limpio(f["RazonSocialProveedor"] or f["NombreProveedor"], 120),
                                       "rut": f["RutProveedor"], "fecha": f["FechaEnvioOferta"],
                                       "nombre_oferta": limpio(f["Nombre de la Oferta"], 160),
                                       "estado": f["Estado Oferta"], "lineas": {}, "seleccionada": []})
        o["lineas"].setdefault(f["Correlativo"], f)
        if f["Oferta seleccionada"] == "Seleccionada":
            o["seleccionada"].append(f["Correlativo"])
    return por_rut


def filas_oferta(oferta: dict, items: list[dict]) -> tuple[list[list], float]:
    filas, total = [], 0.0
    for it in items:
        f = oferta["lineas"].get(it["linea"])
        if f is None:
            continue
        pu = a_numero(f["MontoUnitarioOferta"]) or 0
        cant = a_numero(f["Cantidad Ofertada"]) or 0
        tot = a_numero(f["Valor Total Ofertado"]) or 0
        total += tot
        filas.append([it["linea"], it["descripcion"], it["unidad"], cant, pu, tot,
                      limpio(f["DescripcionProveedor"], 300)])
    return filas, total


CABECERA_OFERTA = ["Ítem", "Descripción", "Unidad", "Cantidad", "Precio unitario", "Total",
                   "Detalle del oferente"]


def escribir_oferta_xlsx(ruta: Path, oferta: dict, lic: dict, filas: list[list], total: float) -> None:
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Oferta"
    ws.append([f"Oferta económica · {lic['codigo']} · {lic['nombre']}"])
    ws.append(["Oferente", oferta["nombre"]])
    ws.append(["RUT", oferta["rut"]])
    ws.append(["Fecha de envío", oferta["fecha"]])
    ws.append(["Moneda", lic["moneda"]])
    ws.append([])
    ws.append(CABECERA_OFERTA)
    for f in filas:
        ws.append(f)
    ws.append([])
    ws.append(["", "Total ofertado", "", "", "", total])
    wb.save(ruta)


def escribir_oferta_csv(ruta: Path, oferta: dict, lic: dict, filas: list[list], total: float) -> None:
    filas_txt = [[f[0], f[1], f[2], num(f[3]), num(f[4]), num(f[5]), f[6]] for f in filas]
    filas_txt.append(["", "Total ofertado", "", "", "", num(total), ""])
    titulo = f"Oferta económica · {lic['codigo']} · {oferta['nombre']} · RUT {oferta['rut']}"
    escribir_csv(ruta, titulo, CABECERA_OFERTA, filas_txt)


def main(entrada: str, salida: str, numero: str, especialidad: str, ruts_persona: str | None = None) -> None:
    origen = Path(entrada)
    destino = Path(salida)
    destino.mkdir(parents=True, exist_ok=True)
    filas, alias = anonimizar(leer(origen), leer_ruts(ruts_persona))
    f0 = filas[0]
    lic = {"codigo": f0["CodigoExterno"], "nombre": limpio(f0["Nombre"], 160),
           "moneda": f0["Moneda Adquisicion"]}
    n = int(numero)
    items = lineas(filas)

    with open(destino / "fuente-datos-abiertos.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(f0.keys()), delimiter=";")
        w.writeheader()
        w.writerows(filas)

    titulo = f"Itemizado · {lic['nombre']} · {lic['codigo']} (REAL, Mercado Público)"
    escribir_csv(destino / "itemizado.csv", titulo, ["Código", "Descripción", "Unidad", "Cantidad"],
                 [[codigo(n, it["linea"]), it["descripcion"], it["unidad"], num(it["cantidad"])]
                  for it in items])
    escribir_csv(destino / "catalogo.csv", "", ["Código", "Nombre", "Unidad", "Especialidad", "Sinónimos"],
                 [[codigo(n, it["linea"]), it["descripcion"], it["unidad"], especialidad,
                   f"Línea {it['linea']} {lic['codigo']}"] for it in items])

    resumen_ofertas = []
    for k, oferta in enumerate(sorted(ofertas(filas).values(), key=lambda o: o["nombre"]), start=1):
        filas_o, total = filas_oferta(oferta, items)
        extension = "xlsx" if k % 2 else "csv"
        nombre_archivo = f"cot-{k}-{slug(oferta['nombre'])}.{extension}"
        escribir = escribir_oferta_xlsx if extension == "xlsx" else escribir_oferta_csv
        escribir(destino / nombre_archivo, oferta, lic, filas_o, total)
        resumen_ofertas.append({
            "archivo": nombre_archivo, "oferente": oferta["nombre"], "rut": oferta["rut"],
            "anonimizado": oferta["rut"] == "XX.XXX.XXX-X", "fecha_envio": oferta["fecha"],
            "nombre_oferta": oferta["nombre_oferta"], "estado_oferta": oferta["estado"],
            "lineas_ofertadas": len(filas_o), "lineas_licitacion": len(items),
            "total_ofertado": round(total, 2), "lineas_adjudicadas": sorted(set(oferta["seleccionada"]), key=int)})

    mes = (origen / ".origen").read_text(encoding="utf-8").strip().removeprefix("lic_").removesuffix(".csv")
    fuente = {
        "id_licitacion": lic["codigo"], "nombre": f0["Nombre"].strip(), "organismo": f0["NombreOrganismo"].strip(),
        "unidad_compra": f0["NombreUnidad"].strip(), "comuna": f0["ComunaUnidad"].strip(),
        "region": f0["RegionUnidad"].strip(), "region_codigo": region(f0["RegionUnidad"]),
        "tipo": f0["Tipo"], "moneda": lic["moneda"], "estado": f0["Estado"],
        "fecha_publicacion": f0["FechaPublicacion"], "fecha_cierre": f0["FechaCierre"],
        "fecha_adjudicacion": f0["FechaAdjudicacion"], "monto_estimado_total": a_numero(f0["MontoEstimado"]),
        "monto_estimado_visible": f0["VisibilidadMonto"] == "1",
        "numero_oferentes_declarado": f0["NumeroOferentes"],
        "url_ficha": URL_FICHA.format(lic["codigo"]),
        "url_archivo_masivo": URL_MASIVO.format(mes),
        "archivo_mensual": f"lic_{mes}.csv",
        "fecha_descarga": date.today().isoformat(),
        "especialidad_asignada": especialidad, "numero_en_kit": n,
        "lineas": len(items), "ofertas": resumen_ofertas,
        "adjudicados": sorted({o["oferente"] for o in resumen_ofertas if o["lineas_adjudicadas"]}),
        "oferentes_anonimizados": len(alias),
    }
    (destino / "fuente.json").write_text(json.dumps(fuente, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{lic['codigo']}: {len(items)} líneas, {len(resumen_ofertas)} ofertas, {len(alias)} anonimizadas")


if __name__ == "__main__":
    main(*sys.argv[1:6])
