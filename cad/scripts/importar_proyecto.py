"""Importa un proyecto del paquete «Documentación tipo» de la Hack 2026 CChC a `cad/data/proyectos/<id>/`.

Copia los planos DXF tal como vienen y deja el presupuesto (hojas Parámetros, Cubicaciones, Presupuesto
y APU del Excel) en un `proyecto.json` que el motor lee sin necesitar Excel.

    cd cad
    uv run --with openpyxl python scripts/importar_proyecto.py <carpeta del paquete descomprimido>

La carpeta es la que trae `LEEME.md` y una subcarpeta por proyecto (`A_...`, `B_...`). Todo el paquete es
FICTICIO (lo dice su LEEME): nombres, direcciones, empresas y cifras.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

import openpyxl

DESTINO = Path(__file__).resolve().parents[1] / "data" / "proyectos"
FUENTE = "Hack 2026 CChC · Documentación tipo de proyectos (paquete ficticio de la organización)"

# id del proyecto → lo que dice el LEEME del paquete (ubicación y tipología)
FICHAS = {
    "A": {"id": "mirador-los-aromos", "nombre": "Edificio Mirador Los Aromos", "comuna": "Ñuñoa",
          "region": "Metropolitana de Santiago", "tipologia": "14 pisos + 2 subterráneos",
          "estructura": "Muros y losas de hormigón armado"},
    "B": {"id": "parque-los-boldos", "nombre": "Condominio Parque Los Boldos", "comuna": "San Pedro de la Paz",
          "region": "Biobío", "tipologia": "3 pisos, sin subterráneo",
          "estructura": "Muros y losas de hormigón armado"},
}


def _n(v):
    return round(float(v), 6) if isinstance(v, (int, float)) else None


def _item(v) -> str | None:
    """«3.1» puede venir como número 3.1 (y «3.10» como 3.1): se lee del texto de la celda."""
    if v is None:
        return None
    return str(v).strip()


def leer_presupuesto(ruta: Path) -> dict:
    valores = openpyxl.load_workbook(ruta, data_only=True)
    formulas = openpyxl.load_workbook(ruta)

    parametros = {}
    for fila in valores["Parámetros"].iter_rows(min_row=6, values_only=True):
        cod, desc, valor, unidad, fuente = (list(fila) + [None] * 5)[:5]
        if cod and isinstance(valor, (int, float)):
            parametros[str(cod)] = {"descripcion": desc, "valor": _n(valor), "unidad": unidad, "fuente": fuente}

    cub = {}
    hoja_v, hoja_f = valores["Cubicaciones"], formulas["Cubicaciones"]
    for fv, ff in zip(hoja_v.iter_rows(min_row=6), hoja_f.iter_rows(min_row=6)):
        item = _item(ff[0].value if ff[0].data_type == "s" else ff[0].value)
        if item and fv[2].value:
            cub[(item, fv[1].value)] = {"criterio": str(fv[3].value), "cantidad": _n(fv[4].value)}

    partidas, capitulo, totales = [], None, {}
    for fila in valores["Presupuesto"].iter_rows(min_row=7, values_only=True):
        item, desc, unidad, cantidad, pu, total, _clp, _inc, nota = (list(fila) + [None] * 9)[:9]
        if item is None and desc:
            totales[str(desc)] = _n(total)
            continue
        if item is None:
            continue
        if unidad is None:
            capitulo = {"item": _item(item), "nombre": desc}
            continue
        c = cub.get((_item(item), desc), {})
        partidas.append({
            "item": _item(item), "capitulo": capitulo["item"] if capitulo else None,
            "capitulo_nombre": capitulo["nombre"] if capitulo else None,
            "descripcion": desc, "unidad": unidad, "criterio": c.get("criterio"),
            "cantidad": _n(cantidad), "pu_uf": _n(pu), "total_uf": _n(total), "nota": nota,
        })

    apu, actual = [], None
    for fila in valores["APU"].iter_rows(min_row=5, values_only=True):
        f = [c for c in fila if c is not None]
        if not f:
            continue
        if len(f) == 2 and isinstance(f[0], str) and re.fullmatch(r"[A-Z]{2}", f[0]):
            m = re.search(r"\[(.+?)\]\s*$", str(f[1]))
            actual = {"codigo": f[0], "nombre": re.sub(r"\s*\[.+?\]\s*$", "", str(f[1])),
                      "unidad": m.group(1) if m else None, "recursos": [], "total_clp": None, "total_uf": None}
            apu.append(actual)
        elif actual and f[0] == "Recurso":
            continue
        elif actual and isinstance(f[0], str) and f[0].startswith("Total por") and "($)" in f[0]:
            actual["total_clp"] = _n(f[-1])
        elif actual and isinstance(f[0], str) and f[0].startswith("Total por") and "(UF)" in f[0]:
            actual["total_uf"] = _n(f[-1])
        elif actual and len(f) >= 5:
            actual["recursos"].append({"recurso": f[0], "unidad": f[1], "cantidad": _n(f[2]),
                                       "precio_clp": _n(f[3]), "subtotal_clp": _n(f[4])})
    return {"parametros": parametros, "partidas": partidas, "apu": apu, "totales": totales}


def importar(carpeta: Path) -> Path:
    letra = carpeta.name[0]
    ficha = FICHAS[letra]
    destino = DESTINO / ficha["id"]
    (destino / "planos").mkdir(parents=True, exist_ok=True)
    planos = []
    for dxf in sorted((carpeta / "planos").glob("*.dxf")):
        shutil.copyfile(dxf, destino / "planos" / dxf.name)
        planos.append(dxf.name)
    excel = next(carpeta.glob("01_Presupuesto_*.xlsx"))
    datos = {
        **ficha,
        "ficticio": True,
        "fuente": {"titulo": FUENTE, "carpeta": carpeta.name, "presupuesto": excel.name,
                   "nota": "Todos los nombres, direcciones, empresas y cifras son ficticios (LEEME del paquete)."},
        "planos": planos,
        **leer_presupuesto(excel),
    }
    ruta = destino / "proyecto.json"
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return ruta


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    raiz = Path(sys.argv[1]).expanduser()
    carpetas = sorted(p for p in raiz.iterdir() if p.is_dir() and p.name[:2] in ("A_", "B_"))
    if not carpetas:
        sys.exit(f"No encontré las carpetas A_… y B_… en {raiz}")
    for c in carpetas:
        print("importado:", importar(c))


if __name__ == "__main__":
    main()
