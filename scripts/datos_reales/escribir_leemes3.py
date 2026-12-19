"""Como `escribir_leemes.py`, pero solo para las licitaciones de la rama `nico/datos-reales-3`
(municipalidades de Arica y Parinacota, Tarapacá, Antofagasta, Atacama, Coquimbo, O'Higgins y Maule):
escribe el LEEME.md de cada una (las de `notas3.json`) y el índice `estudio/ejemplos/reales/LEEME-3.md`.

Uso: python -I escribir_leemes3.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from escribir_leemes import AQUI, RAIZ, leeme_licitacion

CABECERA = AQUI / "indice_cabecera3.md"


def fila_indice(carpeta, nota: dict) -> tuple[str, int]:
    f = json.loads((carpeta / "fuente.json").read_text(encoding="utf-8"))
    completas = sum(1 for o in f["ofertas"] if o["lineas_ofertadas"] == f["lineas"])
    fila = (f"| [{f['id_licitacion']}]({f['id_licitacion']}/LEEME.md) | {f['nombre'][:70]} | "
            f"{f['organismo'][:45]} | {f['region_codigo']} | {f['lineas']} | {len(f['ofertas'])} "
            f"({completas} completas) | {f['fecha_adjudicacion'][:10]} | {nota.get('corto', '')} |")
    return fila, len(f["ofertas"])


def main() -> None:
    notas = json.loads((AQUI / "notas3.json").read_text(encoding="utf-8"))
    filas, total_ofertas = [], 0
    for id_lic, nota in notas.items():
        carpeta = RAIZ / id_lic
        (carpeta / "LEEME.md").write_text(leeme_licitacion(carpeta, nota), encoding="utf-8")
        fila, n = fila_indice(carpeta, nota)
        filas.append(fila)
        total_ofertas += n
    cuerpo = CABECERA.read_text(encoding="utf-8")
    cuerpo = (cuerpo.replace("{{N_LIC}}", str(len(filas))).replace("{{N_OF}}", str(total_ofertas))
              .replace("{{TABLA}}", "\n".join(filas)))
    (RAIZ / "LEEME-3.md").write_text(cuerpo, encoding="utf-8")


if __name__ == "__main__":
    main()
