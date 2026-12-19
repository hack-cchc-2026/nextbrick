"""Operaciones del motor en JSON: lo que comparten el servidor MCP, la CLI y la API HTTP.

Cada función recibe `Datos` y argumentos simples, y devuelve dicts listos para `json.dumps`
(o texto/bytes para SVG y DXF). Los errores de uso (id desconocido, régimen inválido) son
`KeyError`/`ValueError` con mensaje en castellano; cada puerta los traduce a su manera.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Any

from .comparar import buscar_zonas as _buscar_zonas
from .comparar import comparar as _comparar
from .datos import Datos
from .emplazar import MODOS_DISTANCIAMIENTO, Posicion, emplazar
from .modelos import REGIMENES
from .motor import Evaluacion, EvaluacionAmbos, evaluar

REGIMENES_TODOS = (*REGIMENES, "ambos")


def a_json(obj: Any) -> Any:
    """Dataclasses, tuplas y demás → tipos JSON (sin el campo `crudo`, que repite el archivo)."""
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return {f.name: a_json(getattr(obj, f.name)) for f in dataclasses.fields(obj) if f.name != "crudo"}
    if isinstance(obj, dict):
        return {str(k): a_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [a_json(v) for v in obj]
    return obj


def validar_regimen(regimen: str, *, permitir_ambos: bool = True) -> str:
    validos = REGIMENES_TODOS if permitir_ambos else REGIMENES
    if regimen not in validos:
        raise ValueError(f"Régimen desconocido «{regimen}»: use uno de {', '.join(validos)}.")
    return regimen


def validar_modo(modo: str) -> str:
    if modo not in MODOS_DISTANCIAMIENTO:
        raise ValueError(f"Modo de distanciamiento desconocido «{modo}»: use uno de {', '.join(MODOS_DISTANCIAMIENTO)}.")
    return modo


def posicion_desde(d: dict[str, Any] | None) -> Posicion | None:
    """{"x": .., "y": .., "rotacion_grados": ..} → Posicion (metros del lote, grados antihorarios)."""
    if not d:
        return None
    try:
        return Posicion(float(d["x"]), float(d["y"]), float(d.get("rotacion_grados") or 0.0))
    except (KeyError, TypeError, ValueError) as e:
        raise ValueError("El emplazamiento debe ser {\"x\": metros, \"y\": metros, \"rotacion_grados\": grados}.") from e


# --------------------------------------------------------------------------- catálogo


def resumen_vit(v) -> dict[str, Any]:
    xs, ys = [p[0] for p in v.huella], [p[1] for p in v.huella]
    return {"id": v.id, "nombre": v.nombre, "fabricante": v.fabricante, "pisos": v.pisos,
            "altura_total_m": v.altura_total_m, "unidades": v.unidades,
            "huella_m": [round(max(xs) - min(xs), 2), round(max(ys) - min(ys), 2)],
            "sup_edificada_total_m2": v.sup_edificada_total_m2, "ficticio": v.ficticio}


def listar_vit(datos: Datos) -> list[dict[str, Any]]:
    return [resumen_vit(v) for _, v in sorted(datos.vits().items())]


def cargar_vit(datos: Datos, vit_id: str) -> dict[str, Any]:
    return a_json(datos.vit(vit_id))


def resumen_lote(lo) -> dict[str, Any]:
    return {"id": lo.id, "nombre": lo.nombre, "comuna": lo.comuna, "region_codigo": lo.region_codigo,
            "zona": lo.zona, "centro": {"lon": lo.centro[0], "lat": lo.centro[1]} if lo.centro else None,
            "ancho_calle_m": lo.ancho_calle_m, "ficticio": lo.ficticio,
            "historia": lo.crudo.get("historia") if isinstance(lo.crudo, dict) else None}


def listar_lotes(datos: Datos) -> list[dict[str, Any]]:
    return [resumen_lote(lo) for _, lo in sorted(datos.lotes().items())]


def buscar_lote(datos: Datos, lote_id: str | None = None, lon: float | None = None,
                lat: float | None = None) -> dict[str, Any]:
    """Un lote por id (con su zona), o la zona del plan regulador en un punto (lon, lat)."""
    if lote_id:
        lo = datos.lote(lote_id)
        z = datos.zona_de_lote(lo)
        return {"lote": a_json(lo), "historia": lo.crudo.get("historia") if isinstance(lo.crudo, dict) else None,
                "zona": z.a_dict() if z else None}
    if lon is None or lat is None:
        raise ValueError("Indique lote_id, o lon y lat.")
    z = datos.zona_en_punto(lon, lat)
    cerca = [resumen_lote(lo) for lo in datos.lotes().values()
             if lo.centro and abs(lo.centro[0] - lon) < 0.01 and abs(lo.centro[1] - lat) < 0.01]
    return {"punto": {"lon": lon, "lat": lat}, "zona": z.a_dict() if z else None, "lotes_cercanos": cerca,
            "nota": None if z else "El punto no cae en ninguna zona de los planes reguladores cargados."}


# --------------------------------------------------------------------------- motor


def evaluar_ids(datos: Datos, vit_id: str, lote_id: str, *, regimen: str = "general",
                emplazamiento: dict[str, Any] | None = None, modo_distanciamiento: str = "por_fachada",
                incluir_verdes: bool = False) -> Evaluacion | EvaluacionAmbos:
    validar_regimen(regimen)
    validar_modo(modo_distanciamiento)
    return evaluar(datos, vit_id, lote_id, regimen=regimen, posicion=posicion_desde(emplazamiento),
                   modo_distanciamiento=modo_distanciamiento, incluir_verdes=incluir_verdes)


def resultado(ev: Evaluacion | EvaluacionAmbos, *, con_svg: bool = False) -> dict[str, Any]:
    """Resultado JSON; con `con_svg` cada régimen lleva su plano en `svg` (texto)."""
    d = ev.a_dict()
    if con_svg:
        from .svg import dibujar_svg

        if isinstance(ev, EvaluacionAmbos):
            d["general"]["svg"] = dibujar_svg(ev.general)
            d["art_6_2_9"]["svg"] = dibujar_svg(ev.art_6_2_9)
        else:
            d["svg"] = dibujar_svg(ev)
    return d


def emplazar_ids(datos: Datos, vit_id: str, lote_id: str, *, regimen: str = "general",
                 emplazamiento: dict[str, Any] | None = None, modo_distanciamiento: str = "por_fachada") -> dict[str, Any]:
    validar_regimen(regimen, permitir_ambos=False)
    validar_modo(modo_distanciamiento)
    vit, lote = datos.vit(vit_id), datos.lote(lote_id)
    e = emplazar(vit, lote, datos.zona_de_lote(lote), datos.normativa(), regimen=regimen,
                 posicion=posicion_desde(emplazamiento), modo_distanciamiento=modo_distanciamiento)
    return e.a_dict()


def complementar_ids(datos: Datos, vit_id: str, lote_id: str, *, regimen: str = "general",
                     incluir_verdes: bool = False) -> dict[str, Any]:
    validar_regimen(regimen, permitir_ambos=False)
    ev = evaluar(datos, vit_id, lote_id, regimen=regimen, incluir_verdes=incluir_verdes)
    assert isinstance(ev, Evaluacion)
    return {"vit": vit_id, "lote": lote_id, "regimen": regimen, "veredicto": ev.veredicto, **ev.complementos}


def comparar_lotes(datos: Datos, vit_id: str, lote_ids: list[str] | None = None, *, regimen: str = "general",
                   pesos: dict[str, float] | None = None, modo_distanciamiento: str = "por_fachada") -> dict[str, Any]:
    validar_regimen(regimen)
    validar_modo(modo_distanciamiento)
    return _comparar(datos, vit_id, lote_ids, regimen=regimen, pesos=pesos, modo_distanciamiento=modo_distanciamiento)


def buscar_zonas(datos: Datos, vit_id: str, **kw: Any) -> dict[str, Any]:
    validar_regimen(kw.get("regimen", "general"))
    return _buscar_zonas(datos, vit_id, **kw)


def svg_ids(datos: Datos, vit_id: str, lote_id: str, *, regimen: str = "general",
            emplazamiento: dict[str, Any] | None = None, modo_distanciamiento: str = "por_fachada") -> str:
    from .svg import dibujar_svg

    validar_regimen(regimen, permitir_ambos=False)
    return dibujar_svg(evaluar_ids(datos, vit_id, lote_id, regimen=regimen, emplazamiento=emplazamiento,
                                   modo_distanciamiento=modo_distanciamiento))


def dxf_ids(datos: Datos, vit_id: str, lote_id: str, *, regimen: str = "general",
            emplazamiento: dict[str, Any] | None = None, modo_distanciamiento: str = "por_fachada") -> bytes:
    from .dxf import dxf_bytes

    validar_regimen(regimen, permitir_ambos=False)
    return dxf_bytes(evaluar_ids(datos, vit_id, lote_id, regimen=regimen, emplazamiento=emplazamiento,
                                 modo_distanciamiento=modo_distanciamiento))


def nombre_archivo(vit_id: str, lote_id: str, regimen: str, ext: str) -> str:
    return f"{vit_id}__{lote_id}__{regimen}.{ext}"


def guardar(contenido: str | bytes, carpeta: str | Path, nombre: str) -> Path:
    ruta = Path(carpeta).expanduser() / nombre
    ruta.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(contenido, bytes):
        ruta.write_bytes(contenido)
    else:
        ruta.write_text(contenido, encoding="utf-8")
    return ruta.resolve()
