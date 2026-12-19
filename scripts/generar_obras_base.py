"""Genera los respaldos de las 4 OBRAS BASE de la demo (las que «Limpiar demo» deja siempre).

    uv run python scripts/generar_obras_base.py

Tres obras reales de Mercado Público (de `estudio/ejemplos/reales/<código>/`) y el respaldo de Lota
(la misma 3017-14-LE26 con sus 6 cotizaciones, con otro nombre e id, por si falla el correo en
vivo). Levanta el backend en memoria (sin red ni modelo), crea cada obra como lo haría una persona
(itemizado y cotizaciones; Lota con el mismo correo `[NB:nueva]` del guion y su historial) y la
exporta con `respaldo.exportar`, con el id fijo, `origen = ejemplo`, sin auditoría ni corrida del
agente y con las fechas cambiadas por `reinicio_demo.FECHA_RESPALDO` (determinista).

Escribe en `estudio/ejemplos/obras-base/<carpeta>/respaldos/`: `inicial.json` (el respaldo) y
`demo.json` (el manifiesto de `reinicio_demo`, con `base: true`). Imprime los hallazgos por
Brickie de cada obra, contados después de restaurar el respaldo en una instancia limpia.
"""

from __future__ import annotations

import json
import os
import sys
from collections import Counter
from dataclasses import dataclass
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
from scripts import generar_respaldos_lota as lota  # noqa: E402
from scripts.generar_respaldos_coigues import BASE, _cliente, _fijar_fechas, _ok  # noqa: E402

REALES = RAIZ / "estudio" / "ejemplos" / "reales"
SALIDA = RAIZ / "estudio" / "ejemplos" / "obras-base"
HISTORIAL_LOTA = "../../obra-lota/historico-proveedores.csv"  # relativo a la carpeta de la obra
PUNTO = reinicio_demo.PUNTO_INICIAL


@dataclass(frozen=True)
class ObraBase:
    carpeta: str
    licitacion_id: str
    nombre: str
    codigo: str | None  # código de Mercado Público en `reales/` (None: el respaldo de Lota)


OBRAS: tuple[ObraBase, ...] = (
    ObraBase("aeropuerto-el-tepual", "base-aeropuerto-el-tepual",
             "Mejoramientos Aeropuerto El Tepual · Puerto Montt", "1409-12-LE25"),
    ObraBase("materiales-cet-copiapo", "base-materiales-cet-copiapo",
             "Materiales de construcción CET · Copiapó", "1173453-11-L124"),
    ObraBase("cubiertas-rancagua", "base-cubiertas-rancagua",
             "Mantención de cubiertas de colegios · Rancagua", "557639-44-LE25"),
    ObraBase("lota-respaldo", "lota-807-respaldo",
             "Materiales proyecto 807 PMU-E · Lota (respaldo)", None),
)


def brickie(h: dict) -> str:
    """Igual que `integranteDe` del front (`web/js/personajes.js`)."""
    paso, tipo = h["paso"], h["tipo"]
    if paso in ("02", "03"):
        return "uni"
    if paso == "04":
        return "billi" if tipo == "precio_fuera_de_rango" else "compi"
    return {"05": "archi", "06": "dell"}.get(paso, "?")


def _rut_publico(oferta: dict) -> str | None:
    """El RUT solo si es de empresa (los anonimizados vienen como `XX.XXX.XXX-X`)."""
    rut = oferta.get("rut") or ""
    if oferta.get("anonimizado") or "X" in rut.upper()[:-1]:
        return None
    return rut or None


def _crear_real(c: TestClient, obra: ObraBase) -> str:
    carpeta = REALES / str(obra.codigo)
    fuente = json.loads((carpeta / "fuente.json").read_text(encoding="utf-8"))
    itemizado = carpeta / "itemizado.csv"
    campos = {"nombre": obra.nombre, "obra": fuente["nombre"][:90],
              "region": fuente["region_codigo"],
              "especialidad": fuente["especialidad_asignada"], "origen": "ejemplo"}
    lid = _ok(c.post(f"{BASE}/licitaciones", data=campos, files={"itemizado": (
        itemizado.name, itemizado.read_bytes(), "text/csv")}), 201)["id"]
    for oferta in fuente["ofertas"]:
        datos = {"oferente": oferta["oferente"]}
        rut = _rut_publico(oferta)
        if rut:
            datos["rut"] = rut
        ruta = carpeta / oferta["archivo"]
        _ok(c.post(f"{BASE}/licitaciones/{lid}/cotizaciones", data=datos,
                   files={"archivo": (ruta.name, ruta.read_bytes(), "application/octet-stream")}))
    return lid


def _crear_lota(c: TestClient) -> str:
    lota._cargar_historial(c)
    return lota._crear(c, "<lota-respaldo@generar.example>", cotizaciones=True)


def _exportar(c: TestClient, lid: str, obra: ObraBase) -> dict:
    """El respaldo con el id fijo, el nombre limpio y `origen = ejemplo`."""
    crudo = _ok(c.get(f"{BASE}/licitaciones/{lid}/respaldo"))
    texto = json.dumps(crudo, ensure_ascii=False).replace(
        f"{PREFIJO_LOCAL}{_id_corto(lid)}-", f"{PREFIJO_LOCAL}{_id_corto(obra.licitacion_id)}-")
    datos = json.loads(texto)
    secciones = {**datos["secciones"], "auditoria": [], "corrida_agente": None,
                 "consultas_guardadas": {}}
    limpio = respaldo._reubicar({**datos, "secciones": secciones}, lid, obra.licitacion_id)
    lic = limpio["licitacion"]
    definicion = {k: v for k, v in lic["definicion"].items() if k != "correo"}
    cabecera = {**definicion["licitacion"], "nombre": obra.nombre}
    if obra.codigo:  # el formulario no trae comuna: la de la ficha
        fuente = json.loads((REALES / obra.codigo / "fuente.json").read_text(encoding="utf-8"))
        cabecera = {**cabecera, "comuna": fuente.get("comuna") or cabecera.get("comuna")}
    definicion = {**definicion, "origen": "ejemplo", "licitacion": cabecera}
    return _fijar_fechas({**limpio, "licitacion": {**lic, "nombre": obra.nombre,
                                                   "definicion": definicion}})


def _manifiesto(obra: ObraBase, n_cotizaciones: int) -> dict:
    fuente = (f"Obra REAL de Mercado Público ({obra.codigo}), de estudio/ejemplos/reales/"
              f"{obra.codigo}/." if obra.codigo else
              "Respaldo de la obra REAL de Lota (3017-14-LE26) con sus 6 cotizaciones, por si "
              "falla el correo en vivo.")
    manifiesto = {
        "nota": f"OBRA BASE: «Limpiar demo» la deja en «{PUNTO}» y nunca la borra. {fuente} "
                "Lo genera scripts/generar_obras_base.py.",
        "base": True, "licitacion_id": obra.licitacion_id, "nombre": obra.nombre,
        "puntos": [{"punto": PUNTO, "archivo": "inicial.json",
                    "descripcion": f"Con sus {n_cotizaciones} cotizaciones, sin decisiones ni "
                                   "adjudicación."}],
        "olvidar_sinonimos": [],
    }
    return {**manifiesto, "historial_proveedores": HISTORIAL_LOTA} if obra.codigo is None \
        else manifiesto


def _hallazgos_restaurado(datos: dict, obra: ObraBase) -> dict[str, int]:
    """Hallazgos por Brickie después de restaurar el respaldo en una instancia limpia."""
    c = _cliente()
    if obra.codigo is None:
        lota._cargar_historial(c)
    r = c.post(f"{BASE}/licitaciones/respaldo", params={"reemplazar": 1}, json=datos)
    if r.status_code >= 300:
        sys.exit(f"No se pudo restaurar {obra.licitacion_id}: {r.status_code} {r.text[:300]}")
    hallazgos = _ok(c.get(f"{BASE}/licitaciones/{obra.licitacion_id}/hallazgos"))
    return dict(Counter(brickie(h) for h in hallazgos))


def generar_una(obra: ObraBase) -> dict[str, Any]:
    with mock.patch.object(reinicio_demo, "obras_registradas", lambda *a, **k: {}):
        c = _cliente()
        lid = _crear_real(c, obra) if obra.codigo else _crear_lota(c)
        datos = _exportar(c, lid, obra)
    n = len(datos["secciones"]["cotizaciones_subidas"])
    return {"inicial.json": datos, reinicio_demo.MANIFIESTO: _manifiesto(obra, n)}


def _escribir(ruta: Path, datos: Any) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                    encoding="utf-8")
    print(f"✓ {ruta.relative_to(RAIZ)}")


def main() -> int:
    for obra in OBRAS:
        archivos = generar_una(obra)
        for nombre, datos in archivos.items():
            _escribir(SALIDA / obra.carpeta / "respaldos" / nombre, datos)
        n = len(archivos["inicial.json"]["secciones"]["cotizaciones_subidas"])
        print(f"  {obra.licitacion_id}: {n} cotizaciones, hallazgos por Brickie "
              f"{_hallazgos_restaurado(archivos['inicial.json'], obra)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
