"""Calcula, por licitación, observaciones objetivas de cada oferta (total frente a la mediana,
líneas omitidas, línea más alejada de la mediana) para escribir `notas4.json` a mano encima.

Uso: python -I notas_auto4.py ID [ID ...]  → imprime JSON
"""
import csv
import json
import statistics
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2] / "estudio" / "ejemplos" / "reales"


def num(t: str) -> float:
    try:
        return float((t or "").replace(",", "."))
    except ValueError:
        return 0.0


def analizar(carpeta: Path) -> dict:
    f = json.loads((carpeta / "fuente.json").read_text(encoding="utf-8"))
    pu: dict[str, dict[str, float]] = {}
    with open(carpeta / "fuente-datos-abiertos.csv", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter=";"):
            nombre = r["RazonSocialProveedor"]
            if nombre and num(r["MontoUnitarioOferta"]) > 0:
                pu.setdefault(r["Correlativo"], {})[nombre] = num(r["MontoUnitarioOferta"])
    med_linea = {l: statistics.median(v.values()) for l, v in pu.items() if len(v) >= 2}
    totales = [o["total_ofertado"] for o in f["ofertas"] if o["lineas_ofertadas"] == f["lineas"] and o["total_ofertado"] > 0]
    med_total = statistics.median(totales) if totales else None
    salida = {}
    for o in f["ofertas"]:
        peor = None
        for l, v in pu.items():
            if o["oferente"] in v and l in med_linea and med_linea[l] > 0:
                r = v[o["oferente"]] / med_linea[l]
                if peor is None or abs(r - 1) > abs(peor[1] - 1):
                    peor = (l, r)
        partes = []
        if o["lineas_ofertadas"] < f["lineas"]:
            partes.append(f"oferta {o['lineas_ofertadas']} de {f['lineas']} líneas")
        if med_total and o["lineas_ofertadas"] == f["lineas"]:
            partes.append(f"total {o['total_ofertado'] / med_total:.2f}x la mediana de las completas")
        if peor and (peor[1] > 2 or peor[1] < 0.5):
            partes.append(f"línea {peor[0]} a {peor[1]:.2f}x la mediana de esa línea")
        if o["lineas_adjudicadas"]:
            partes.append(f"adjudicada en {len(o['lineas_adjudicadas'])} línea(s)")
        salida[o["archivo"]] = "; ".join(partes).capitalize() + "." if partes else ""
    return salida


if __name__ == "__main__":
    print(json.dumps({i: analizar(RAIZ / i) for i in sys.argv[1:]}, ensure_ascii=False, indent=1))
