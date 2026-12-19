"""Compara lo que respondió la API con el `esperado` de cada paso y corre un caso entero."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from scripts.bordes.corredor import (BASE, MAX_S, OFERENTE_ITEMIZADO, Contexto, Json, Paso,
                                     ResultadoCaso, _json, ejecutar, invariantes)

TOLERANCIA_NETO = 0.02


def _hallazgos(ctx: Contexto) -> list[Json]:
    r = ctx.cliente.get(f"{BASE}/licitaciones/{ctx.lic_id}/hallazgos")
    if r.status_code != 200:
        return []
    return [h for h in r.json() if h.get("tipo") != "ficha_proveedor"]


def _inventados(ctx: Contexto, hallazgos: list[Json]) -> list[str]:
    """Hallazgos con un código fuera del itemizado o de un oferente que no cotizó."""
    malos = []
    for h in hallazgos:
        codigo, oferente = h.get("codigo"), h.get("oferente")
        if codigo and ctx.codigos and codigo not in ctx.codigos:
            malos.append(f"hallazgo {h['tipo']} con código {codigo} fuera del itemizado")
        if oferente and oferente != OFERENTE_ITEMIZADO and oferente not in ctx.oferentes:
            malos.append(f"hallazgo {h['tipo']} de «{oferente}», que no cotizó")
    return malos


def _revisar_hallazgos(ctx: Contexto, esperado: Json, oferente: str | None) -> list[str]:
    claves = ("hallazgos_tipo", "hallazgos_tipo_alguno", "hallazgo_en", "sin_hallazgos_tipo",
              "omisiones_min", "sin_hallazgos_otros")
    todos = _hallazgos(ctx)
    problemas = _inventados(ctx, todos)
    if not any(k in esperado for k in claves):
        return problemas
    propios = [h for h in todos if oferente is None or h.get("oferente") == oferente]
    pares = {(h["tipo"], h.get("codigo")) for h in propios}
    tipos = {h["tipo"] for h in propios}

    def hay(tipo: str, codigo: str | None) -> bool:
        return tipo in tipos if codigo is None else (tipo, codigo) in pares
    for tipo, codigo in esperado.get("hallazgos_tipo", []):
        if not hay(tipo, codigo):
            problemas.append(f"falta hallazgo {tipo} {codigo or ''}".rstrip())
    alguno = esperado.get("hallazgos_tipo_alguno")
    if alguno and not any(hay(t, c) for t, c in alguno):
        problemas.append(f"falta alguno de {alguno}")
    con_codigo = {h.get("codigo") for h in propios}
    for codigo in esperado.get("hallazgo_en", []):
        if codigo not in con_codigo:
            problemas.append(f"ningún hallazgo en {codigo}")
    for tipo in esperado.get("sin_hallazgos_tipo", []):
        n = sum(1 for h in propios if h["tipo"] == tipo)
        if n:
            problemas.append(f"{n} hallazgo(s) {tipo} que no deberían estar")
    ajenos = [h for h in todos if oferente is not None and h.get("oferente") != oferente
              and h.get("oferente") != OFERENTE_ITEMIZADO]
    for tipo in esperado.get("sin_hallazgos_otros", []):
        de_otros = sorted({f"{h['oferente']} ({h.get('codigo')})" for h in ajenos
                           if h["tipo"] == tipo})
        if de_otros:
            problemas.append(f"hallazgo {tipo} en ofertas limpias: {', '.join(de_otros)}")
    minimo = esperado.get("omisiones_min")
    n_omision = sum(1 for h in propios if h["tipo"] == "omision")
    if minimo is not None and n_omision < minimo:
        problemas.append(f"{n_omision} omisiones (se esperaban ≥ {minimo})")
    return problemas


def _neto(ctx: Contexto, oferente: str | None) -> float | None:
    detalle = _json(ctx.cliente.get(f"{BASE}/licitaciones/{ctx.lic_id}")) or {}
    return next((c.get("neto_ofertado") for c in detalle.get("cotizaciones") or []
                 if c.get("oferente") == oferente), None)


def _igual(nombre: str, obtenido: Any, esperado: Any) -> list[str]:
    return [] if obtenido == esperado else [f"{nombre}={obtenido!r} (se esperaba {esperado!r})"]


def _revisar_cuerpo(cuerpo: Any, esperado: Json, status: int) -> list[str]:
    c = cuerpo if isinstance(cuerpo, dict) else {}
    problemas: list[str] = []
    texto = " ".join(str(c.get(k) or "") for k in ("detail", "motivo"))
    for trozo in esperado.get("detalle_contiene", []):
        if trozo.lower() not in texto.lower():
            problemas.append(f"el mensaje no menciona «{trozo}»: {texto[:160]!r}")
    if status >= 400:
        return problemas
    simples = {"partidas_leidas": "partidas_leidas", "version": "version",
               "estado_correo": "estado", "duplicado": "duplicado", "oferente": "oferente",
               "partidas": "partidas"}
    for clave, campo in simples.items():
        if clave in esperado:
            problemas += _igual(campo, c.get(campo), esperado[clave])
    if "rut_valido" in esperado and status == 200:
        problemas += _igual("rut_valido", c.get("rut_valido"), esperado["rut_valido"])
    avisos = " ".join(c.get("avisos_lectura") or [])
    problemas += [f"avisos sin «{a}»" for a in esperado.get("avisos_contiene", [])
                  if a not in avisos]
    if "adjuntos_cargados" in esperado:
        cargados = ((c.get("resumen") or {}).get("adjuntos_cargados"))
        problemas += _igual("adjuntos_cargados", cargados, esperado["adjuntos_cargados"])
    if "partidas_dudosas_min" in esperado and status == 201:
        if (c.get("partidas_dudosas") or 0) < esperado["partidas_dudosas_min"]:
            problemas.append(f"partidas_dudosas={c.get('partidas_dudosas')} (se esperaba ≥ "
                             f"{esperado['partidas_dudosas_min']})")
    if "ignoradas" in esperado:
        ignoradas = [str(i) for i in c.get("ignoradas") or []]
        faltan = [x for x in esperado["ignoradas"] if not any(x in i for i in ignoradas)]
        problemas += [f"no se listó como ignorada: {x}" for x in faltan]
    return problemas


def _revisar_estado(ctx: Contexto, esperado: Json, oferente: str | None) -> list[str]:
    problemas: list[str] = []
    if "neto_clp" in esperado:
        neto = _neto(ctx, oferente)
        meta = esperado["neto_clp"]
        if neto is None or abs(neto - meta) > abs(meta) * TOLERANCIA_NETO:
            problemas.append(f"neto {neto} (se esperaba ≈ {meta})")
    detalle = None
    if "cotizaciones" in esperado or "version_vigente" in esperado:
        detalle = _json(ctx.cliente.get(f"{BASE}/licitaciones/{ctx.lic_id}")) or {}
    if "cotizaciones" in esperado:
        problemas += _igual("cotizaciones", len(detalle.get("cotizaciones") or []),
                            esperado["cotizaciones"])
    if "version_vigente" in esperado and oferente:
        r = ctx.cliente.get(f"{BASE}/licitaciones/{ctx.lic_id}/cotizaciones/{oferente}/versiones")
        versiones = (_json(r) or {}).get("versiones") or [] if r.status_code == 200 else []
        problemas += _igual("versiones", len(versiones), esperado["version_vigente"])
    return problemas


def revisar_paso(ctx: Contexto, paso: Json, r: Any, segundos: float) -> list[str]:
    esperado = paso.get("esperado") or {}
    problemas = invariantes(r, segundos, esperado.get("max_s", MAX_S))
    status = r.status_code
    if esperado.get("status") and status not in esperado["status"]:
        problemas.append(f"HTTP {status} (se esperaba {esperado['status']}): {r.text[:200]}")
        return problemas
    cuerpo = _json(r)
    problemas += _revisar_cuerpo(cuerpo, esperado, status)
    if ctx.lic_id and status < 400 and paso["accion"] != "catalogo":
        oferente = (cuerpo or {}).get("oferente") if isinstance(cuerpo, dict) else None
        oferente = oferente or paso.get("oferente")
        problemas += _revisar_hallazgos(ctx, esperado, oferente)
        problemas += _revisar_estado(ctx, esperado, oferente)
    return problemas


def _resumen(r: Any) -> str:
    c = _json(r)
    if not isinstance(c, dict):
        return f"{len(r.content)} bytes" if r.status_code == 200 else ""
    if r.status_code >= 400:
        return str(c.get("detail"))[:140]
    partes = [f"{k}={c[k]}" for k in ("partidas_leidas", "version", "estado", "partidas",
                                      "partidas_dudosas", "duplicado") if k in c]
    if c.get("hallazgos_nuevos") is not None:
        partes.append(f"hallazgos_nuevos={len(c['hallazgos_nuevos'])}")
    if c.get("motivo"):
        partes.append(f"motivo={str(c['motivo'])[:80]}")
    return ", ".join(partes)


def crear_base(ctx: Contexto, raiz: Path, casos: Json) -> None:
    base = casos["base"]
    r = ejecutar(ctx, raiz, {"accion": "crear_licitacion", "itemizado": base["itemizado"]}, casos)
    assert r.status_code == 201, r.text
    r = ejecutar(ctx, raiz, {"accion": "presupuesto", "archivo": base["presupuesto"]}, casos)
    assert r.status_code == 200, r.text
    invitados = (raiz / base["invitados"]).read_text(encoding="utf-8")
    r = ctx.cliente.post(f"{BASE}/licitaciones/{ctx.lic_id}/invitados", content=invitados,
                         headers={"Content-Type": "application/json"})
    assert r.status_code == 201, r.text


def correr_caso(ctx: Contexto, raiz: Path, casos: Json, caso: Json) -> ResultadoCaso:
    ctx.lic_id, ctx.codigos, ctx.oferentes = None, set(), set()
    if caso["base"]:
        crear_base(ctx, raiz, casos)
    pasos = []
    for paso in caso["pasos"]:
        inicio = time.perf_counter()
        try:
            r = ejecutar(ctx, raiz, paso, casos)
        except Exception as e:  # noqa: BLE001 - el TestClient re-lanza lo que el backend no captura
            pasos.append(Paso(paso["accion"], 500, time.perf_counter() - inicio,
                              [f"excepción sin capturar: {type(e).__name__}: {e}"[:300]]))
            continue
        segundos = time.perf_counter() - inicio
        problemas = revisar_paso(ctx, paso, r, segundos)
        pasos.append(Paso(paso["accion"], r.status_code, segundos, problemas, _resumen(r)))
    if ctx.lic_id:
        ctx.cliente.delete(f"{BASE}/licitaciones/{ctx.lic_id}")
    return ResultadoCaso(caso["id"], caso["titulo"], caso["deberia"], pasos)
