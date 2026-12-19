"""Corre los casos de `estudio/ejemplos/bordes/casos.json` contra la API y dice qué pasó.

No importa nada del generador: lo usan `scripts/probar_bordes.py` (en memoria o `--api`) y
`estudio/tests/test_casos_borde.py`. `Cliente` es cualquier cosa con `get/post/put/delete` al
estilo de httpx (el `TestClient` de FastAPI o un `httpx.Client`).
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from scripts.bordes.relleno import armar

BORDES = Path(__file__).resolve().parents[2] / "estudio" / "ejemplos" / "bordes"
BASE = "/api/estudio"
MAX_S = 10.0
TIPOS = {".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
         ".csv": "text/csv", ".pdf": "application/pdf", ".json": "application/json",
         ".jpg": "image/jpeg", ".zip": "application/zip", ".xls": "application/vnd.ms-excel"}
OFERENTE_ITEMIZADO = "Itemizado del estudio"
_INGLES = re.compile(r"\b(Field required|Internal Server Error|Input should|value is not|"
                     r"Traceback|Not Found|Method Not Allowed)\b")
Json = dict[str, Any]


class Cliente(Protocol):
    def get(self, url: str, **kw: Any) -> Any: ...
    def post(self, url: str, **kw: Any) -> Any: ...
    def put(self, url: str, **kw: Any) -> Any: ...
    def delete(self, url: str, **kw: Any) -> Any: ...


@dataclass
class Paso:
    accion: str
    status: int
    segundos: float
    problemas: list[str] = field(default_factory=list)
    resumen: str = ""


@dataclass
class ResultadoCaso:
    id: str
    titulo: str
    deberia: str
    pasos: list[Paso]

    @property
    def ok(self) -> bool:
        return all(not p.problemas for p in self.pasos)

    @property
    def problemas(self) -> list[str]:
        return [f"{p.accion}: {x}" for p in self.pasos for x in p.problemas]


@dataclass
class Contexto:
    cliente: Cliente
    secreto: str
    lic_id: str | None = None
    codigos: set[str] = field(default_factory=set)
    oferentes: set[str] = field(default_factory=set)
    esperar_subida: Callable[[], None] = lambda: None


def cargar_casos(raiz: Path = BORDES) -> Json:
    return json.loads((raiz / "casos.json").read_text(encoding="utf-8"))


def _archivo(raiz: Path, ruta: str) -> tuple[str, bytes, str]:
    p = raiz / ruta
    return p.name, p.read_bytes(), TIPOS.get(p.suffix.lower(), "application/octet-stream")


def _json(r: Any) -> Any:
    try:
        return r.json()
    except ValueError:
        return None


def invariantes(r: Any, segundos: float, max_s: float) -> list[str]:
    """Lo que vale para todo paso: nada de 5xx, rechazos con texto legible, tiempo."""
    problemas = []
    if r.status_code >= 500:
        problemas.append(f"HTTP {r.status_code}: {r.text[:200]}")
    elif r.status_code >= 400:
        detalle = (_json(r) or {}).get("detail") if isinstance(_json(r), dict) else None
        if not isinstance(detalle, str) or not detalle.strip():
            problemas.append(f"rechazo sin texto legible: {str(detalle)[:200]}")
        elif _INGLES.search(detalle):
            problemas.append(f"rechazo en inglés: {detalle[:200]}")
    if segundos > max_s:
        problemas.append(f"tardó {segundos:.1f} s (máximo {max_s:.0f} s)")
    return problemas


# --- acciones ------------------------------------------------------------------------------

def _crear(ctx: Contexto, raiz: Path, paso: Json, base: Json) -> Any:
    nombre, datos, tipo = _archivo(raiz, paso["itemizado"])
    r = ctx.cliente.post(f"{BASE}/licitaciones", data={
        "nombre": paso.get("nombre", base["nombre"]), "obra": base["obra"],
        "region": paso.get("region", base["region"]), "especialidad": base["especialidad"]},
        files={"itemizado": (nombre, datos, tipo)})
    if r.status_code == 201:
        cuerpo = r.json()
        ctx.lic_id = cuerpo["id"]
        ctx.codigos = _codigos(ctx)
    return r


def _codigos(ctx: Contexto) -> set[str]:
    r = ctx.cliente.get(f"{BASE}/licitaciones/{ctx.lic_id}/presupuesto")
    filas = (_json(r) or {}).get("partidas") or [] if r.status_code == 200 else []
    codigos = {f.get("codigo") for f in filas if isinstance(f, dict)}
    if codigos - {None}:
        return codigos - {None}
    detalle = _json(ctx.cliente.get(f"{BASE}/licitaciones/{ctx.lic_id}")) or {}
    return {i.get("codigo") for i in detalle.get("itemizado") or [] if i.get("codigo")}


def _contenido(raiz: Path, paso: Json) -> tuple[str, bytes, str]:
    if paso.get("generar"):
        return armar(raiz, paso["generar"])
    return _archivo(raiz, paso["archivo"])


def _subir(ctx: Contexto, raiz: Path, paso: Json) -> Any:
    ctx.esperar_subida()
    nombre, datos, tipo = _contenido(raiz, paso)
    campos = {k: v for k, v in (("oferente", paso.get("oferente")), ("rut", paso.get("rut")))
              if v is not None}
    r = ctx.cliente.post(f"{BASE}/licitaciones/{ctx.lic_id}/cotizaciones", data=campos,
                         files={"archivo": (nombre, datos, tipo)})
    if r.status_code == 200:
        ctx.oferentes.add(r.json().get("oferente") or paso.get("oferente"))
    return r


def _correo(ctx: Contexto, raiz: Path, paso: Json, marca: str) -> Any:
    _, datos, _ = _contenido(raiz, paso)
    texto = datos.decode("utf-8").replace(marca, ctx.lic_id or "sin-licitacion")
    r = ctx.cliente.post(f"{BASE}/ingesta/correo", content=texto.encode("utf-8"),
                         headers={"X-Ingesta-Secreto": ctx.secreto,
                                  "Content-Type": "application/json"})
    cuerpo = _json(r)
    if r.status_code == 200 and isinstance(cuerpo, dict) and cuerpo.get("oferente"):
        ctx.oferentes.add(cuerpo["oferente"])
    return r


def ejecutar(ctx: Contexto, raiz: Path, paso: Json, casos: Json) -> Any:
    accion = paso["accion"]
    if accion == "subir":
        return _subir(ctx, raiz, paso)
    if accion == "correo":
        return _correo(ctx, raiz, paso, casos["marca_licitacion"])
    if accion == "crear_licitacion":
        return _crear(ctx, raiz, paso, casos["base"])
    if accion == "presupuesto":
        return ctx.cliente.put(f"{BASE}/licitaciones/{ctx.lic_id}/presupuesto",
                               files={"archivo": _archivo(raiz, paso["archivo"])})
    if accion == "catalogo":
        return ctx.cliente.post(f"{BASE}/catalogo/importar",
                                files={"archivo": _archivo(raiz, paso["archivo"])})
    if accion == "leer":
        return ctx.cliente.get(f"{BASE}/licitaciones/{ctx.lic_id}/{paso['ruta']}")
    raise ValueError(f"acción desconocida: {accion}")
