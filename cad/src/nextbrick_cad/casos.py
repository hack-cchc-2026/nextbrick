"""Casos reales: lo que un arquitecto calculó a mano, contra lo que dice el motor.

`data/casos/casos-reales.json` (o el archivo de `NEXTBRICK_CAD_CASOS`) trae casos con esta forma:

    {"casos": [{"id", "vit", "lote", "regimen", "veredicto_esperado",
                "chequeos_esperados": {"<id del chequeo>": {"estado", "valor", "limite", "tolerancia"}},
                "calculo", "por_que_importa"}]}

Para cada caso se evalúa la VIT en el lote con ese régimen y se compara el veredicto y, por cada
chequeo esperado, el estado y los valores numéricos (dentro de la tolerancia). Lo usan el test
`tests/test_casos_reales.py`, la CLI (`nextbrick-cad casos`) y la herramienta MCP `correr_casos`.

Opcionales en un caso: `emplazamiento` {x, y, rotacion_grados}, `modo_distanciamiento`. Con
`regimen: "ambos"`, `veredicto_esperado` y `chequeos_esperados` pueden venir por régimen
({"general": …, "art_6_2_9": …}). Un id de chequeo puede ser también una condición del art. 6.2.9
(`patio_min` o `condicion-patio_min`).
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
from typing import Any

from .datos import Datos, ErrorDatos
from .formato import num_es

ENV_CASOS = "NEXTBRICK_CAD_CASOS"
RUTA_CASOS = Path("casos") / "casos-reales.json"
TOLERANCIA_POR_OMISION = 0.01
REGIMENES_CASO = ("general", "art_6_2_9")


def ruta_casos(datos: Datos, ruta: str | Path | None = None) -> Path:
    if ruta is not None:
        return Path(ruta)
    if os.environ.get(ENV_CASOS):
        return Path(os.environ[ENV_CASOS])
    return Path(datos.raiz) / RUTA_CASOS


def cargar_casos(datos: Datos, ruta: str | Path | None = None) -> list[dict[str, Any]]:
    """Lista de casos. `FileNotFoundError` si no existe el archivo; `ErrorDatos` si la forma no es la acordada."""
    r = ruta_casos(datos, ruta)
    if not r.exists():
        raise FileNotFoundError(f"No hay archivo de casos en {r}")
    try:
        crudo = json.loads(r.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ErrorDatos(f"{r}: no es un JSON válido ({e})") from e
    casos = crudo.get("casos") if isinstance(crudo, dict) else crudo
    if not isinstance(casos, list):
        raise ErrorDatos(f"{r}: se esperaba {{\"casos\": [...]}}")
    for i, c in enumerate(casos):
        for k in ("id", "vit", "lote"):
            if not c.get(k):
                raise ErrorDatos(f"{r}: casos[{i}] no trae «{k}»")
    return casos


# --------------------------------------------------------------------------- comparación


def _es_num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _num(x: Any) -> Any:
    """Acepta números escritos como texto («8,21», «0.35»)."""
    if isinstance(x, str):
        try:
            return float(x.replace(",", "."))
        except ValueError:
            return x
    return x


def _igual(esperado: Any, obtenido: Any, tol: float) -> bool:
    e, o = _num(esperado), _num(obtenido)
    if _es_num(e) and _es_num(o):
        return abs(e - o) <= tol + 1e-9
    if e is None or o is None:
        return e is None and o is None
    return str(e).strip().lower() == str(o).strip().lower()


def _buscar(ver: Any, cid: str) -> Any:
    cid2 = cid.removeprefix("condicion-")
    for c in [*ver.chequeos, *ver.condiciones]:
        if c.id in (cid, cid2):
            return c
    return None


def _txt(x: Any) -> str:
    if x is None:
        return "—"
    if _es_num(x):
        return num_es(x, 4)
    return str(x)


def _comparar_regimen(ver: Any, veredicto_esp: Any, chequeos_esp: dict[str, Any], regimen: str) -> tuple[list[dict], int]:
    difs: list[dict[str, Any]] = []
    comparados = 0
    if veredicto_esp is not None:
        comparados += 1
        if veredicto_esp != ver.veredicto:
            difs.append({"regimen": regimen, "chequeo": None, "campo": "veredicto", "esperado": veredicto_esp,
                         "obtenido": ver.veredicto, "tolerancia": None})
    for cid, esp in (chequeos_esp or {}).items():
        c = _buscar(ver, cid)
        if c is None:
            difs.append({"regimen": regimen, "chequeo": cid, "campo": "existe", "esperado": "sí", "obtenido": "no",
                         "tolerancia": None, "nota": f"el motor no emite «{cid}» con el régimen {regimen}"})
            continue
        if not isinstance(esp, dict):
            esp = {"estado": esp}
        tol = esp.get("tolerancia")
        tol = TOLERANCIA_POR_OMISION if tol is None else float(tol)
        for campo in ("estado", "valor", "limite"):
            if campo not in esp:
                continue
            comparados += 1
            obt = getattr(c, campo)
            ok = (esp[campo] == obt) if campo == "estado" else _igual(esp[campo], obt, tol)
            if not ok:
                difs.append({"regimen": regimen, "chequeo": cid, "campo": campo, "esperado": esp[campo], "obtenido": obt,
                             "tolerancia": tol if campo != "estado" else None, "unidad": c.unidad, "frase_motor": c.frase})
    return difs, comparados


def _por_regimen(x: Any, regimen: str, multiple: bool) -> Any:
    if multiple and isinstance(x, dict) and set(x) & set(REGIMENES_CASO):
        return x.get(regimen)
    return x


def correr_caso(datos: Datos, caso: dict[str, Any]) -> dict[str, Any]:
    from .motor import evaluar
    from .servicios import posicion_desde

    regimen = caso.get("regimen") or "general"
    out: dict[str, Any] = {
        "id": caso["id"], "vit": caso["vit"], "lote": caso["lote"], "regimen": regimen,
        "veredicto_esperado": caso.get("veredicto_esperado"), "veredicto_obtenido": None,
        "calculo": caso.get("calculo"), "por_que_importa": caso.get("por_que_importa"),
        "diferencias": [], "comparados": 0,
    }
    try:
        ev = evaluar(datos, caso["vit"], caso["lote"], regimen=regimen,
                     posicion=posicion_desde(caso.get("emplazamiento")),
                     modo_distanciamiento=caso.get("modo_distanciamiento") or "por_fachada")
    except (KeyError, ValueError) as e:
        out.update(resultado="ERROR", ok=False, error=str(e).strip("'\""))
        return out
    multiple = regimen == "ambos"
    pares = [(r, getattr(ev, r).verificacion) for r in REGIMENES_CASO] if multiple else [(regimen, ev.verificacion)]
    for r, ver in pares:
        difs, n = _comparar_regimen(ver, _por_regimen(caso.get("veredicto_esperado"), r, multiple),
                                    _por_regimen(caso.get("chequeos_esperados") or {}, r, multiple), r)
        out["diferencias"] += difs
        out["comparados"] += n
    out["veredicto_obtenido"] = ev.veredictos if multiple else ev.veredicto
    out["ok"] = not out["diferencias"]
    out["resultado"] = "OK" if out["ok"] else "DIFIERE"
    return out


def correr_casos(datos: Datos, ruta: str | Path | None = None, ids: list[str] | None = None) -> dict[str, Any]:
    casos = cargar_casos(datos, ruta)
    if ids:
        casos = [c for c in casos if c["id"] in ids]
    res = [correr_caso(datos, c) for c in casos]
    return {
        "archivo": str(ruta_casos(datos, ruta)),
        "total": len(res),
        "ok": sum(r["resultado"] == "OK" for r in res),
        "difieren": sum(r["resultado"] == "DIFIERE" for r in res),
        "errores": sum(r["resultado"] == "ERROR" for r in res),
        "casos": res,
    }


def describir_diferencia(d: dict[str, Any]) -> str:
    if d["campo"] == "veredicto":
        return f"[{d['regimen']}] veredicto: se esperaba {d['esperado']}, el motor dice {d['obtenido']}"
    if d["campo"] == "existe":
        return f"[{d['regimen']}] {d.get('nota')}"
    tol = f" (tolerancia {_txt(d['tolerancia'])})" if d.get("tolerancia") is not None else ""
    uni = f" {d['unidad']}" if d.get("unidad") else ""
    return (f"[{d['regimen']}] {d['chequeo']}.{d['campo']}: se esperaba {_txt(d['esperado'])}{uni}, "
            f"el motor da {_txt(d['obtenido'])}{uni}{tol}")


def tabla_casos(res: dict[str, Any], *, detalle: bool = True) -> str:
    """Tabla de texto: caso → esperado vs obtenido → OK / DIFIERE / ERROR."""
    def ver(v: Any) -> str:
        if isinstance(v, dict):
            return " / ".join(f"{k[:7]}: {v.get(k)}" for k in REGIMENES_CASO if k in v)
        return str(v) if v is not None else "—"

    filas = [("caso", "VIT × lote", "régimen", "esperado", "obtenido", "resultado")]
    for c in res["casos"]:
        filas.append((c["id"], f"{c['vit']} × {c['lote']}", c["regimen"], ver(c["veredicto_esperado"]),
                      ver(c["veredicto_obtenido"]) if c["resultado"] != "ERROR" else "error", c["resultado"]))
    anchos = [max(len(f[i]) for f in filas) for i in range(len(filas[0]))]
    lineas = []
    for j, f in enumerate(filas):
        lineas.append("  ".join(x.ljust(anchos[i]) for i, x in enumerate(f)).rstrip())
        if j == 0:
            lineas.append("  ".join("-" * a for a in anchos))
    if detalle:
        for c in res["casos"]:
            if c["resultado"] == "OK":
                continue
            lineas.append("")
            lineas.append(f"{c['id']} — {c['resultado']}")
            if c.get("error"):
                lineas.append(f"  error: {c['error']}")
            for d in c["diferencias"]:
                lineas.append("  · " + describir_diferencia(d))
            if c.get("calculo"):
                lineas.append(f"  cálculo del caso: {c['calculo']}")
    lineas.append("")
    lineas.append(f"{res['total']} casos: {res['ok']} OK, {res['difieren']} DIFIERE, {res['errores']} ERROR "
                  f"({res['archivo']})")
    return "\n".join(lineas)
