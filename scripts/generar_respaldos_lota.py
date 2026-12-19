"""Genera los respaldos de «Reiniciar demo» de la obra REAL de Lota (3017-14-LE26).

    uv run python scripts/generar_respaldos_lota.py

Levanta el backend en memoria (sin red ni modelo), carga el historial de adjudicaciones y manda el
mismo correo `[NB:nueva]` del guion (`obra-lota/correo-demo/GUION-CORREO.md`). Exporta con
`respaldo.exportar`:
  - `cero.json`: recién creada por correo (itemizado, región 08, comuna Lota), sin cotizaciones;
  - `completa.json`: con las 6 cotizaciones del correo (Camino B), sin decisiones,
    adjudicación ni corridas del agente.
Quedan con el id que ya tiene producción (el del correo real), sin auditoría ni corrida del
agente y con las fechas cambiadas por `reinicio_demo.FECHA_RESPALDO` (determinista). Escribe
también `respaldos/demo.json` (el manifiesto de `reinicio_demo`): el punto por omisión es
`sin_licitacion`, para repetir el correo, y `crear_por_correo` restaura `cero` cuando llega
`itemizado-lota.xlsx`. Mientras genera, `reinicio_demo` no reconoce la obra (si no, el correo
restauraría el respaldo viejo en vez de crearla de cero).
"""

from __future__ import annotations

import base64
import json
import os
import sys
from pathlib import Path
from typing import Any
from unittest import mock

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "estudio" / "src"))
os.environ.setdefault("INGESTA_SECRETO", "generar-respaldos-local")

from fastapi.testclient import TestClient  # noqa: E402

from nextbrick_estudio import reinicio_demo, respaldo  # noqa: E402
from nextbrick_estudio.emparejar_local import PREFIJO_LOCAL, _id_corto  # noqa: E402
from scripts.generar_respaldos_coigues import (  # noqa: E402
    BASE, TIPOS, _cliente, _fijar_fechas, _ok, textos_dudosos)

CARPETA = RAIZ / "estudio" / "ejemplos" / "obra-lota"
CORREO_DEMO = CARPETA / "correo-demo"
SALIDA = CARPETA / "respaldos"
ID_PRODUCCION = "licitacion-materiales-proyecto-807-pmu-e-lota-66b9ac"
ITEMIZADO = "itemizado-lota.xlsx"
ASUNTO = "[NB:nueva] Licitación Materiales proyecto 807 PMU-E · Lota"
TEXTO = "Región del Biobío. Comuna: Lota."
CORREO_FIJO = {"id_mensaje": "<obra-lota-respaldo@nextbrick.example>", "bandeja_id": None}
PUNTOS = (
    {"punto": "sin_licitacion", "archivo": None,
     "descripcion": "Sin la licitación: se crea en vivo mandando el correo [NB:nueva] del guion "
                    "(itemizado-lota.xlsx y las 6 cotizaciones)."},
    {"punto": "cero", "archivo": "cero.json",
     "descripcion": "Recién creada por correo: el itemizado de 69 líneas, sin cotizaciones."},
    {"punto": "completa", "archivo": "completa.json",
     "descripcion": "Con las 6 cotizaciones del correo, sin decisiones ni adjudicación."},
)
CREAR_POR_CORREO = {"punto": "cero", "archivos": [ITEMIZADO]}


def _adjunto(ruta: Path) -> dict:
    contenido = ruta.read_bytes()
    return {"Name": ruta.name, "ContentType": TIPOS[ruta.suffix],
            "Content": base64.b64encode(contenido).decode(), "ContentLength": len(contenido)}


def correo_nueva(message_id: str, cotizaciones: bool = True) -> dict:
    """El correo del guion: `[NB:nueva]` con el itemizado y (Camino B) las 6 cotizaciones."""
    rutas = [CORREO_DEMO / ITEMIZADO, *(sorted(CORREO_DEMO.glob("cot-*")) if cotizaciones
                                        else ())]
    return {"From": "demo@example.com", "FromName": "Demo", "To": "x@example.com",
            "OriginalRecipient": "x@example.com", "Subject": ASUNTO, "MessageID": message_id,
            "TextBody": TEXTO, "Attachments": [_adjunto(r) for r in rutas]}


def _enviar(c: TestClient, correo: dict) -> dict:
    return _ok(c.post(f"{BASE}/ingesta/correo", json=correo,
                      headers={"X-Ingesta-Secreto": os.environ["INGESTA_SECRETO"]}))


def _cargar_historial(c: TestClient) -> None:
    ruta = CARPETA / "historico-proveedores.csv"
    _ok(c.post(f"{BASE}/historico/proveedores", params={"modo": "sumar"},
               files={"archivo": (ruta.name, ruta.read_bytes(), "text/csv")}))


def _sin_datos_del_correo(datos: dict) -> dict:
    """El correo de origen (id de mensaje y bandeja) cambia en cada corrida: se fija."""
    lic = datos["licitacion"]
    definicion = {**lic["definicion"], "correo": dict(CORREO_FIJO)}
    return {**datos, "licitacion": {**lic, "definicion": definicion}}


def _codigos_locales(datos: dict, lid: str) -> dict:
    """Los códigos locales llevan el sufijo del id (`NB-LOC-<id corto>-NNN`): los del id de
    producción, así no cambian entre corridas."""
    viejo = f"{PREFIJO_LOCAL}{_id_corto(lid)}-"
    nuevo = f"{PREFIJO_LOCAL}{_id_corto(ID_PRODUCCION)}-"
    return json.loads(json.dumps(datos, ensure_ascii=False).replace(viejo, nuevo))


def exportar(c: TestClient, lid: str) -> dict:
    datos = _codigos_locales(_ok(c.get(f"{BASE}/licitaciones/{lid}/respaldo")), lid)
    secciones = {**datos["secciones"], "auditoria": [], "corrida_agente": None,
                 "consultas_guardadas": {}}
    limpio = respaldo._reubicar({**datos, "secciones": secciones}, lid, ID_PRODUCCION)
    return _fijar_fechas(_sin_datos_del_correo(limpio))


def _crear(c: TestClient, message_id: str, cotizaciones: bool) -> str:
    d = _enviar(c, correo_nueva(message_id, cotizaciones))
    if not d.get("licitacion_creada"):
        sys.exit(f"El correo no creó la licitación: {d}")
    return d["licitacion_id"]


def generar() -> dict[str, dict]:
    """Los tres archivos de `respaldos/` (nombre -> contenido), sin escribirlos."""
    with mock.patch.object(reinicio_demo, "obras_registradas", lambda *a, **k: {}):
        c = _cliente()
        _cargar_historial(c)
        cero = exportar(c, _crear(c, "<lota-cero@generar.example>", cotizaciones=False))
        c = _cliente()
        _cargar_historial(c)
        lid = _crear(c, "<lota-completa@generar.example>", cotizaciones=True)
        completa = exportar(c, lid)
        dudosos = textos_dudosos(c, lid)
    manifiesto = {
        "nota": "Obra de demo REAL (3017-14-LE26). Lo genera scripts/generar_respaldos_lota.py.",
        "licitacion_id": ID_PRODUCCION, "nombre": cero["licitacion"].get("nombre"),
        "puntos": list(PUNTOS), "olvidar_sinonimos": dudosos,
        "crear_por_correo": CREAR_POR_CORREO}
    return {"cero.json": cero, "completa.json": completa, reinicio_demo.MANIFIESTO: manifiesto}


def _escribir(nombre: str, datos: Any) -> None:
    (SALIDA / nombre).write_text(json.dumps(datos, ensure_ascii=False, indent=1, sort_keys=True)
                                 + "\n", encoding="utf-8")
    print(f"✓ {SALIDA.relative_to(RAIZ) / nombre}")


def main() -> int:
    SALIDA.mkdir(exist_ok=True)
    for nombre, datos in generar().items():
        _escribir(nombre, datos)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
