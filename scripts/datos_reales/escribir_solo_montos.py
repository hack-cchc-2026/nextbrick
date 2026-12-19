"""Escribe `estudio/ejemplos/reales/solo-montos-2.csv` desde la salida de `solo_montos.py`.

Toma solo los ids de la lista elegida (uno por línea) y anonimiza igual que
`armar_licitacion_seguro.py`: personas naturales (RUT < 50 millones) y empresas individuales o con
nombre de persona pasan a «Oferente persona natural N» / «Empresa individual N» con RUT `XX.XXX.XXX-X`.

Uso: python -I escribir_solo_montos.py SALIDA_SOLO_MONTOS.tsv IDS.txt FECHA_ACCESO > solo-montos-2.csv
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import armar_licitacion_seguro as seguro  # noqa: E402

URL_MASIVO = "https://transparenciachc.blob.core.windows.net/lic-da/{}.zip"
COLUMNAS = ["id", "organismo", "region", "nombre_licitacion", "oferente", "rut", "monto", "moneda",
            "adjudicada", "fecha_adjudicacion", "url", "fuente_datos_abiertos", "fecha_acceso"]


def monto(texto: str) -> float:
    """Los masivos vienen con coma decimal y a veces en notación de R sin pérdida («2,4e+07»)."""
    return float((texto or "0").replace(",", "."))


def nombre_anonimo(rut: str, razon: str, alias: dict[str, str]) -> tuple[str, str] | None:
    if seguro.base.es_persona_natural(rut):
        tipo = "Oferente persona natural"
    elif seguro.es_empresa_individual({"RutProveedor": rut, "RazonSocialProveedor": razon}):
        tipo = "Empresa individual"
    else:
        return None
    clave = rut.upper()
    if clave not in alias:
        n = sum(1 for v in alias.values() if v.startswith(tipo)) + 1
        alias[clave] = f"{tipo} {n}"
    return alias[clave], seguro.RUT_ANONIMO


def main(tsv: str, ids_txt: str, fecha: str) -> None:
    ids = [i.strip() for i in Path(ids_txt).read_text(encoding="utf-8").split() if i.strip()]
    elegidos = set(ids)
    w = csv.writer(sys.stdout, delimiter=";")
    w.writerow(COLUMNAS)
    filas = []
    with open(tsv, encoding="utf-8") as fh:
        for linea in fh:
            p = linea.rstrip("\n").split("\t")
            if p[0] in elegidos:
                filas.append(p)
    filas.sort(key=lambda p: (ids.index(p[0]), -monto(p[6])))
    alias_por_lic: dict[str, dict[str, str]] = {}
    for cod, org, reg, nombre, rut, oferente, monto_txt, adj, fecha_adj, mes in filas:
        anon = nombre_anonimo(rut, oferente, alias_por_lic.setdefault(cod, {}))
        oferente, rut = anon if anon else (oferente, rut)
        mes_zip = mes.removeprefix("lic_").removesuffix(".csv")
        w.writerow([cod, org, reg, seguro.sin_contactos(nombre), oferente, rut, f"{monto(monto_txt):.0f}", "CLP", adj, fecha_adj,
                    seguro.base.URL_FICHA.format(cod), URL_MASIVO.format(mes_zip), fecha])


if __name__ == "__main__":
    main(*sys.argv[1:4])
