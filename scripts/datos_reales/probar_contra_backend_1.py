"""Sube cada licitación de `estudio/ejemplos/reales/` a un backend local y guarda lo que pasó.

Por licitación: importa `catalogo.csv`, crea la licitación con `itemizado.csv`, sube
`presupuesto.csv` si existe y cada `cot-*` (respetando el límite de 3 cotizaciones por minuto).
Escribe `resultado.json` en la carpeta: partidas leídas por oferta, hallazgos por tipo, avisos,
errores y tiempos. No compara contra nada esperado: es exploración.

Uso: uv run python scripts/datos_reales/probar_contra_backend_1.py http://127.0.0.1:18770 [--max-ofertas N] [ID ...]

Con --max-ofertas sube solo las primeras N ofertas de cada licitación (por tiempo: 3 por minuto).
"""
import json
import sys
import time
from collections import Counter
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parents[2] / "estudio" / "ejemplos" / "reales"
PAUSA_COTIZACIONES = 21.0  # 3 por minuto
TIMEOUT = 180.0


def post_archivo(cliente: httpx.Client, url: str, ruta: Path, campo: str, datos: dict | None = None,
                 metodo: str = "POST") -> tuple[int, dict | str, float]:
    inicio = time.monotonic()
    with open(ruta, "rb") as fh:
        r = cliente.request(metodo, url, data=datos or {}, files={campo: (ruta.name, fh)})
    duracion = round(time.monotonic() - inicio, 2)
    try:
        return r.status_code, r.json(), duracion
    except ValueError:
        return r.status_code, r.text[:500], duracion


CAMPOS_HALLAZGO = ("tipo", "codigo", "oferente", "valor", "referencia", "delta_pct", "unidad", "texto_original")
MAX_DETALLE = 60


def compacto(hallazgos: list[dict]) -> list[dict]:
    return [{k: h.get(k) for k in CAMPOS_HALLAZGO if h.get(k) is not None} | {"fila": (h.get("fuente") or {}).get("fila")}
            for h in hallazgos[:MAX_DETALLE]]


def resumen_hallazgos(hallazgos: list[dict]) -> dict:
    por_tipo = Counter(h.get("tipo") for h in hallazgos)
    por_oferente: dict[str, Counter] = {}
    for h in hallazgos:
        por_oferente.setdefault(h.get("oferente") or "(licitación)", Counter())[h.get("tipo")] += 1
    return {"total": len(hallazgos), "por_tipo": dict(por_tipo),
            "por_oferente": {k: dict(v) for k, v in por_oferente.items()}, "detalle": compacto(hallazgos)}


def subir_cotizacion(cliente: httpx.Client, api: str, lic_id: str, carpeta: Path, oferta: dict) -> dict:
    datos = {"oferente": oferta["oferente"]}
    if oferta["rut"] and not oferta["anonimizado"]:
        datos["rut"] = oferta["rut"]
    for intento in range(3):
        codigo, cuerpo, dur = post_archivo(cliente, f"{api}/licitaciones/{lic_id}/cotizaciones",
                                           carpeta / oferta["archivo"], "archivo", datos)
        if codigo != 429:
            break
        time.sleep(61)
    item = {"archivo": oferta["archivo"], "oferente": oferta["oferente"], "http": codigo, "segundos": dur,
            "lineas_en_archivo": oferta["lineas_ofertadas"], "total_en_archivo": oferta["total_ofertado"]}
    if codigo == 200 and isinstance(cuerpo, dict):
        nuevos = cuerpo.get("hallazgos_nuevos") or []
        item.update({"partidas_leidas": cuerpo.get("partidas_leidas"), "avisos_lectura": cuerpo.get("avisos_lectura"),
                     "rut_valido": cuerpo.get("rut_valido"), "aviso_rut": cuerpo.get("aviso_rut"),
                     "hallazgos_nuevos_por_tipo": dict(Counter(h.get("tipo") for h in nuevos)),
                     "hallazgos_nuevos": compacto(nuevos)})
    else:
        item["error"] = cuerpo
    return item


def probar(cliente: httpx.Client, api: str, carpeta: Path, max_ofertas: int | None = None) -> dict:
    fuente = json.loads((carpeta / "fuente.json").read_text(encoding="utf-8"))
    res: dict = {"id_licitacion": fuente["id_licitacion"], "fecha_prueba": time.strftime("%Y-%m-%dT%H:%M:%S"),
                 "backend": "local en memoria (sin DATABASE_URL, sin clave de modelo)"}
    codigo, cuerpo, dur = post_archivo(cliente, f"{api}/catalogo/importar", carpeta / "catalogo.csv", "archivo")
    res["catalogo"] = {"http": codigo, "segundos": dur,
                       **({k: cuerpo.get(k) for k in ("agregadas", "actualizadas")} if isinstance(cuerpo, dict) else {}),
                       "dudosas": len(cuerpo.get("dudosas", [])) if isinstance(cuerpo, dict) else cuerpo}
    datos = {"nombre": f"{fuente['nombre'][:90]} (real {fuente['id_licitacion']})",
             "obra": fuente["nombre"][:90], "region": fuente["region_codigo"],
             "especialidad": fuente["especialidad_asignada"]}
    codigo, cuerpo, dur = post_archivo(cliente, f"{api}/licitaciones", carpeta / "itemizado.csv", "itemizado", datos)
    if codigo != 201 or not isinstance(cuerpo, dict):
        res["creacion"] = {"http": codigo, "error": cuerpo, "segundos": dur}
        return res
    lic_id = cuerpo["id"]
    res["creacion"] = {"http": codigo, "segundos": dur, "id_local": lic_id, "partidas": cuerpo.get("partidas"),
                       "partidas_dudosas": cuerpo.get("partidas_dudosas"), "lineas_itemizado": fuente["lineas"]}
    if (carpeta / "presupuesto.csv").exists():
        codigo, cuerpo, dur = post_archivo(cliente, f"{api}/licitaciones/{lic_id}/presupuesto",
                                           carpeta / "presupuesto.csv", "archivo", metodo="PUT")
        res["presupuesto"] = {"http": codigo, "segundos": dur, "respuesta": cuerpo}
    else:
        res["presupuesto"] = "no cargado: no hay presupuesto por partida público"
    res["cotizaciones"] = []
    elegidas = fuente["ofertas"][:max_ofertas] if max_ofertas else fuente["ofertas"]
    res["ofertas_subidas"] = f"{len(elegidas)} de {len(fuente['ofertas'])}"
    for k, oferta in enumerate(elegidas):
        if k:
            time.sleep(PAUSA_COTIZACIONES)
        item = subir_cotizacion(cliente, api, lic_id, carpeta, oferta)
        res["cotizaciones"].append(item)
        print(f"  {oferta['archivo']}: http {item['http']} leídas {item.get('partidas_leidas')}", flush=True)
    r = cliente.get(f"{api}/licitaciones/{lic_id}/hallazgos")
    hallazgos = r.json() if r.status_code == 200 else []
    if isinstance(hallazgos, dict):
        hallazgos = hallazgos.get("hallazgos", [])
    res["hallazgos"] = resumen_hallazgos(hallazgos)
    r = cliente.get(f"{api}/licitaciones/{lic_id}/condiciones")
    res["condiciones_http"] = r.status_code
    r = cliente.get(f"{api}/licitaciones/{lic_id}/ranking")
    res["ranking"] = r.json() if r.status_code == 200 else {"http": r.status_code, "texto": r.text[:300]}
    return res


def main(api_base: str, ids: list[str], max_ofertas: int | None = None) -> None:
    api = api_base.rstrip("/") + "/api/estudio"
    carpetas = [RAIZ / i for i in ids] if ids else sorted(p for p in RAIZ.iterdir() if (p / "fuente.json").exists())
    with httpx.Client(timeout=TIMEOUT) as cliente:
        for n, carpeta in enumerate(carpetas):
            if n:
                time.sleep(PAUSA_COTIZACIONES)
            print(carpeta.name, flush=True)
            res = probar(cliente, api, carpeta, max_ofertas)
            (carpeta / "resultado.json").write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n",
                                                    encoding="utf-8")


if __name__ == "__main__":
    argumentos = sys.argv[2:]
    maximo = None
    if argumentos[:1] == ["--max-ofertas"]:
        maximo, argumentos = int(argumentos[1]), argumentos[2:]
    main(sys.argv[1], argumentos, maximo)
