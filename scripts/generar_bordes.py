"""Genera los casos borde en `estudio/ejemplos/bordes/`: `uv run python scripts/generar_bordes.py`.

Determinista (semilla fija, sin red, sin modelo). Para regenerar también el Excel con contraseña
y el .xls real: `uv run --with msoffcrypto-tool --with xlwt python scripts/generar_bordes.py`
(sin esas librerías se conservan los archivos que ya estén). Todo es FICTICIO: oferentes, RUT y
correos inventados (dominio `.example`); las partidas base vienen del kit
(`scripts/kit_pruebas`). Los archivos grandes (tope de subida, correo de 600 KB) no se
versionan: el corredor los arma en memoria (`generar` en `casos.json`).

Correr los casos: `uv run python scripts/probar_bordes.py` (escribe `informe.md`).
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from bordes import casos_archivos, casos_contenido, casos_correo, casos_licitacion  # noqa: E402
from bordes.base import (INVITADOS, MARCA_LICITACION, REGION_BASE, escribir_csv,  # noqa: E402
                         escribir_json, itemizado_filas, presupuesto_filas)

BORDES = Path(__file__).resolve().parents[1] / "estudio" / "ejemplos" / "bordes"
CONSERVAR = ("archivos/excel-con-contrasena.xlsx", "archivos/excel-antiguo.xls")
GRUPOS = {"contenido": "Contenido raro", "archivos": "Archivos difíciles",
          "correo": "Correo (webhook de ingesta)", "licitacion": "Licitación",
          "escala": "Escala y topes"}


def _base(dir_: Path) -> dict:
    escribir_csv(dir_ / "itemizado.csv", itemizado_filas())
    escribir_csv(dir_ / "presupuesto.csv", presupuesto_filas())
    escribir_json(dir_ / "invitados.json", [
        {"nombre": o.nombre, "rut": o.rut, "contacto": o.contacto} for o in INVITADOS])
    return {"nombre": "Terminaciones · licitación base de casos borde (ficticia)",
            "obra": "Edificio Mirador Los Aromos (ficticio)", "region": REGION_BASE,
            "especialidad": "terminaciones", "itemizado": "base/itemizado.csv",
            "presupuesto": "base/presupuesto.csv", "invitados": "base/invitados.json"}


def _leeme(casos: list[dict]) -> str:
    filas = []
    for grupo, titulo in GRUPOS.items():
        filas.append(f"\n## {titulo}\n\n| Caso | Qué trae | Qué debería pasar | Test |\n"
                     "|---|---|---|---|")
        filas += [f"| `{c['id']}` | {c['titulo']} | {c['deberia']} | "
                  f"{'sí' if c['rapido'] else 'solo corredor'} |"
                  for c in casos if c["grupo"] == grupo]
    return "\n".join([
        "# Casos borde (FICTICIOS)",
        "",
        "Casos extremos para encontrar cómo se rompe NextBrick antes de la demo. Todo es "
        "inventado: oferentes, RUT y correos (`.example`). Las partidas base son las 19 de "
        "terminaciones del kit (`../kit`), y la memoria (catálogo e histórico) es la del kit.",
        "",
        "- Generar: `uv run python scripts/generar_bordes.py` (semilla fija).",
        "- Correr todos contra el backend en memoria (sin modelo, sin límite de subidas): "
        "`uv run python scripts/probar_bordes.py` → escribe `informe.md`.",
        "- Contra un backend levantado: `uv run python scripts/probar_bordes.py --api "
        "http://127.0.0.1:PUERTO --secreto <INGESTA_SECRETO>` (espera entre subidas por el "
        "límite de 3 por minuto).",
        "- Test: `estudio/tests/test_casos_borde.py` corre los casos marcados «sí»; los que "
        "hoy fallan quedan como `xfail` con su razón.",
        "",
        "Lo mínimo para TODO caso, además de lo de la tabla: nunca un 5xx; si se rechaza, "
        "`detail` es un texto (en español); ningún hallazgo con un código que no esté en el "
        "itemizado ni de un oferente que no cotizó; tiempo bajo `max_s` (10 s por defecto).",
        "",
        "`casos.json` trae los pasos y lo esperado de cada caso (claves en "
        "`scripts/bordes/caso.py`). Los archivos de más de 512 KB se arman en la corrida.",
        *filas, ""])


def generar() -> Path:
    guardados = {r: (BORDES / r).read_bytes() for r in CONSERVAR if (BORDES / r).exists()}
    if BORDES.exists():
        shutil.rmtree(BORDES)
    BORDES.mkdir(parents=True)
    for ruta, datos in guardados.items():
        (BORDES / ruta).parent.mkdir(parents=True, exist_ok=True)
        (BORDES / ruta).write_bytes(datos)
    base = _base(BORDES / "base")
    casos = [*casos_contenido.generar(BORDES), *casos_correo.generar(BORDES),
             *casos_archivos.generar(BORDES), *casos_licitacion.generar(BORDES)]
    ids = [c["id"] for c in casos]
    assert len(ids) == len(set(ids)), "ids de caso repetidos"
    escribir_json(BORDES / "casos.json", {
        "nota": "Casos borde (FICTICIOS). Los lee scripts/bordes/corredor.py.",
        "marca_licitacion": MARCA_LICITACION, "base": base,
        "memoria": {"catalogo": "../kit/catalogo.csv",
                    "historico_precios": "../kit/historico-precios.csv"},
        "casos": casos})
    (BORDES / "LEEME.md").write_text(_leeme(casos), encoding="utf-8")
    return BORDES


if __name__ == "__main__":
    print(f"Casos borde escritos en {generar()}")
