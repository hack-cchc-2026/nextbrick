"""Genera los respaldos de «Reiniciar demo» de la obra Conjunto Los Coigües.

    uv run python scripts/generar_respaldos_coigues.py

Levanta el backend en memoria (sin red ni modelo), carga catálogo e histórico, crea la licitación
igual que `scripts/cargar_obra_coigues.py` y exporta con `respaldo.exportar`:
  - `cero.json`: recién creada (itemizado, presupuesto e invitados), sin cotizaciones;
  - `antes_correo.json`: con las 3 cotizaciones que se suben a mano (Cautín, Llaima, Toltén),
    sin decisiones, adjudicación ni corridas del agente. Faltan las 2 que llegan por correo.
Los respaldos quedan con el id de producción, sin auditoría ni corrida del agente y con las
fechas cambiadas por `reinicio_demo.FECHA_RESPALDO` (determinista: correrlo dos veces da lo
mismo). Escribe también `demo.json` (el manifiesto que lee `reinicio_demo`) con los textos de
las partidas dudosas del caso completo (sus sinónimos aprendidos se olvidan al reiniciar).
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "estudio" / "src"))
os.environ.setdefault("INGESTA_SECRETO", "generar-respaldos-local")

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from nextbrick_estudio import reinicio_demo, respaldo  # noqa: E402
from nextbrick_estudio.api import crear_router, crear_servicio_demo  # noqa: E402
from nextbrick_estudio.ingesta_bandeja import BandejaMemoria  # noqa: E402
from nextbrick_estudio.limite import LimitePorIP  # noqa: E402
from nextbrick_estudio.modelos import TipoAlerta  # noqa: E402
from nextbrick_estudio.pipeline import cargar_recursos  # noqa: E402
from nextbrick_estudio.repositorio import RepositorioMemoria  # noqa: E402
from nextbrick_estudio.uf import uf_respaldo  # noqa: E402

CARPETA = RAIZ / "estudio" / "ejemplos" / "obra-coigues"
SALIDA = CARPETA / "respaldos"
ID_PRODUCCION = "climatizacion-y-envolvente-termica-conjunto-los-2518f1"
BASE = "/api/estudio"
TIPOS = {".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
         ".csv": "text/csv", ".pdf": "application/pdf"}
FECHA_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(\+00:00|Z)?$")
PUNTOS = (
    {"punto": "antes_correo", "archivo": "antes_correo.json",
     "descripcion": "Con las 3 cotizaciones subidas a mano (Climatérmica Cautín, Térmica "
                    "Llaima y Envolventes Toltén), sin decisiones ni adjudicación. Faltan las "
                    "2 que llegan por correo (Aislaciones Ñielol y Ventanas del Imperial)."},
    {"punto": "cero", "archivo": "cero.json",
     "descripcion": "Recién creada: itemizado, presupuesto e invitados, sin cotizaciones."},
    {"punto": "sin_licitacion", "archivo": None,
     "descripcion": "Sin la licitación: se crea en vivo mandando el itemizado por correo con "
                    "[NB:nueva]. Después llegan las cotizaciones."},
)
# El correo `[NB:nueva]` con este itemizado restaura `cero` (mismo id) en vez de crear otra.
CREAR_POR_CORREO = {"punto": "cero", "archivos": ["itemizado-coigues.xlsx"]}


def _cliente() -> TestClient:
    servicio = crear_servicio_demo(uf=uf_respaldo(cargar_recursos().config.uf),
                                   repo=RepositorioMemoria())
    bandeja = BandejaMemoria()

    def lim() -> LimitePorIP:
        return LimitePorIP(maximo=10_000)

    app = FastAPI()
    app.include_router(crear_router(
        lambda: servicio, redactor=lambda: None, interprete=lambda: None,
        limite_subidas=lim(), limite_creaciones=lim(), limite_historico=lim(),
        limite_catalogo=lim(), limite_invitados=lim(), limite_ingesta=lim(),
        bandeja_correo=lambda: bandeja), prefix=BASE)
    return TestClient(app)


def _ok(r: Any, codigo: int = 200) -> Any:
    if r.status_code != codigo:
        sys.exit(f"HTTP {r.status_code}: {r.text[:400]}")
    return r.json()


def _archivo(nombre: str) -> dict:
    ruta = CARPETA / nombre
    return {"archivo": (ruta.name, ruta.read_bytes(), TIPOS[ruta.suffix])}


def crear(c: TestClient, caso: dict) -> str:
    """Catálogo, histórico y la licitación con presupuesto e invitados (como el cargador)."""
    _ok(c.post(f"{BASE}/catalogo/importar", files=_archivo("catalogo.csv")))
    for tipo in ("precios", "proveedores"):
        _ok(c.post(f"{BASE}/historico/{tipo}", params={"modo": "sumar"},
                   files=_archivo(f"historico-{tipo}.csv")))
    campos = {k: caso[k] for k in ("nombre", "obra", "region", "especialidad",
                                   "criterio_mandante")}
    itemizado = CARPETA / "itemizado.csv"
    lid = _ok(c.post(f"{BASE}/licitaciones", data=campos, files={"itemizado": (
        itemizado.name, itemizado.read_bytes(), "text/csv")}), 201)["id"]
    _ok(c.put(f"{BASE}/licitaciones/{lid}/presupuesto", files=_archivo("presupuesto.csv")))
    _ok(c.post(f"{BASE}/licitaciones/{lid}/invitados",
               json=json.loads((CARPETA / "invitados.json").read_text(encoding="utf-8"))), 201)
    return lid


def subir_web(c: TestClient, lid: str, caso: dict) -> None:
    for of in (o for o in caso["ofertas"] if not o["por_correo"]):
        _ok(c.post(f"{BASE}/licitaciones/{lid}/cotizaciones",
                   data={"oferente": of["oferente"], "rut": of["rut"]},
                   files=_archivo(of["archivo"])))


def enviar_correos(c: TestClient, lid: str, caso: dict) -> None:
    secreto = os.environ["INGESTA_SECRETO"]
    for of in (o for o in caso["ofertas"] if o["por_correo"]):
        texto = (CARPETA / of["correo"]).read_text(encoding="utf-8")
        _ok(c.post(f"{BASE}/ingesta/correo", headers={"X-Ingesta-Secreto": secreto},
                   json=json.loads(texto.replace("{{LICITACION_ID}}", lid))))


def _fijar_fechas(valor: Any) -> Any:
    if isinstance(valor, str):
        return reinicio_demo.FECHA_RESPALDO if FECHA_ISO.match(valor) else valor
    if isinstance(valor, dict):
        return {k: _fijar_fechas(v) for k, v in valor.items()}
    if isinstance(valor, list):
        return [_fijar_fechas(v) for v in valor]
    return valor


def exportar(c: TestClient, lid: str) -> dict:
    datos = _ok(c.get(f"{BASE}/licitaciones/{lid}/respaldo"))
    secciones = {**datos["secciones"], "auditoria": [], "corrida_agente": None,
                 "consultas_guardadas": {}}
    limpio = respaldo._reubicar({**datos, "secciones": secciones}, lid, ID_PRODUCCION)
    return _fijar_fechas(limpio)


def textos_dudosos(c: TestClient, lid: str) -> list[str]:
    hallazgos = _ok(c.get(f"{BASE}/licitaciones/{lid}/hallazgos"))
    return sorted({h["texto_original"] for h in hallazgos
                   if h["tipo"] == TipoAlerta.CODIGO_DUDOSO.value and h.get("texto_original")})


def _escribir(nombre: str, datos: dict) -> None:
    (SALIDA / nombre).write_text(json.dumps(datos, ensure_ascii=False, indent=1, sort_keys=True)
                                 + "\n", encoding="utf-8")
    print(f"✓ {SALIDA.relative_to(RAIZ) / nombre}")


def generar() -> dict[str, dict]:
    """Los tres archivos de `respaldos/` (nombre -> contenido), sin escribirlos."""
    caso = json.loads((CARPETA / "caso.json").read_text(encoding="utf-8"))
    c = _cliente()
    lid = crear(c, caso)
    cero = exportar(c, lid)
    subir_web(c, lid, caso)
    antes_correo = exportar(c, lid)
    enviar_correos(c, lid, caso)  # solo para saber las partidas dudosas del caso completo
    manifiesto = {
        "nota": "Obra de demo FICTICIA. Lo genera scripts/generar_respaldos_coigues.py.",
        "licitacion_id": ID_PRODUCCION, "nombre": caso["nombre"], "puntos": list(PUNTOS),
        "olvidar_sinonimos": textos_dudosos(c, lid), "crear_por_correo": CREAR_POR_CORREO}
    return {"cero.json": cero, "antes_correo.json": antes_correo,
            reinicio_demo.MANIFIESTO: manifiesto}


def main() -> int:
    SALIDA.mkdir(exist_ok=True)
    for nombre, datos in generar().items():
        _escribir(nombre, datos)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
