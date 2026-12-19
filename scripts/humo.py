"""Prueba de humo de NextBrick: dice en ~20 s si producción (u otra URL) está bien.

    uv run python scripts/humo.py                       # producción, solo lectura
    uv run python scripts/humo.py http://127.0.0.1:8000 # local
    uv run python scripts/humo.py URL --escritura       # además sube una cotización y reinicia

Por defecto no modifica datos: solo GET (y POST /api/cad/verificar, que calcula sin guardar).
Con --escritura sube una oferta real extra (la de 1 de 6 líneas) a la obra base de Rancagua, decide
un hallazgo y al final la deja en `inicial` con «Reiniciar demo»; gasta una corrida del modelo.
Sale con código 1 si algún chequeo falla (los avisos no cambian el código de salida).
"""

from __future__ import annotations

import argparse
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import httpx

URL_PRODUCCION = "https://nextbrick-tawny.vercel.app"
TIMEOUT_S = 45.0
UMBRAL_USO_LLM = 0.8
PRESETS = ("precio", "equilibrado", "cumplimiento")
LICITACIONES = ("base-aeropuerto-el-tepual", "base-materiales-cet-copiapo",
                "base-cubiertas-rancagua", "lota-807-respaldo")  # las obras base
LICITACION_ESCRITURA = "base-cubiertas-rancagua"
COTIZACIONES_BASE = 5
OFERENTE_EJEMPLO = "Humo prueba"
CSV_EJEMPLO = (Path(__file__).resolve().parent.parent / "estudio" / "ejemplos" / "reales"
               / "557639-44-LE25" / "cot-2-empresa-individual-1.csv")
MIME_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
CAD_VIT = "baumax-pequeno-condominio-3p"
CAD_LOTE = "el-quisco-01"  # lote de ejemplo donde la VIT cabe con la norma general

OK, AVISO, FALLA = "ok", "aviso", "falla"
ICONO = {OK: "✅", AVISO: "⚠️ ", FALLA: "❌"}


class Falla(Exception):
    """El chequeo no se cumple."""


class Aviso(Exception):
    """El chequeo pasa, pero hay algo que mirar."""


@dataclass(frozen=True)
class Resultado:
    nombre: str
    estado: str
    detalle: str
    segundos: float


def correr(nombre: str, chequeo: Callable[[], str]) -> Resultado:
    """Ejecuta un chequeo, lo cronometra, imprime su línea y devuelve el resultado."""
    inicio = time.perf_counter()
    try:
        estado, detalle = OK, chequeo()
    except Aviso as e:
        estado, detalle = AVISO, str(e)
    except Falla as e:
        estado, detalle = FALLA, str(e)
    except httpx.HTTPError as e:
        estado, detalle = FALLA, f"error de red: {type(e).__name__}: {e}"
    except Exception as e:  # un chequeo roto no debe tumbar el resto
        estado, detalle = FALLA, f"{type(e).__name__}: {e}"
    r = Resultado(nombre, estado, detalle, time.perf_counter() - inicio)
    print(f"{ICONO[r.estado]} {r.nombre:<50} {r.segundos:5.2f}s  {r.detalle}", flush=True)
    return r


def pedir(cliente: httpx.Client, metodo: str, ruta: str, esperado: int = 200, **kw) -> httpx.Response:
    resp = cliente.request(metodo, ruta, **kw)
    if resp.status_code != esperado:
        raise Falla(f"{metodo} {ruta} -> {resp.status_code} (esperaba {esperado}): {resp.text[:160]}")
    return resp


def json_de(cliente: httpx.Client, ruta: str, **kw):
    return pedir(cliente, "GET", ruta, **kw).json()


# --- Salud y front -------------------------------------------------------------------------

def chequeo_salud(cliente: httpx.Client) -> str:
    d = json_de(cliente, "/api/salud")
    problemas = [c for c, ok in (("ok", d.get("ok")), ("estudio", d.get("modulos", {}).get("estudio")),
                                 ("cad", d.get("modulos", {}).get("cad")),
                                 ("base_datos", d.get("base_datos")), ("llm", d.get("llm")))
                 if not ok]
    if problemas:
        raise Falla(f"en false o vacío: {', '.join(problemas)} · {d}")
    version = d.get("version")
    texto = f"versión {version} · llm {d['llm']}"
    if version == "dev":
        raise Aviso(f"{texto}: el deploy no pasó -e NEXTBRICK_VERSION")
    return texto


def chequeo_uso_llm(cliente: httpx.Client) -> str:
    d = json_de(cliente, "/api/salud")
    hoy, tope = d.get("llm_llamadas_hoy"), d.get("llm_tope_dia")
    if hoy is None or not tope:
        raise Aviso(f"sin datos de uso (hoy={hoy}, tope={tope})")
    texto = f"{hoy}/{tope} llamadas hoy ({hoy / tope:.0%})"
    if hoy / tope > UMBRAL_USO_LLM:
        raise Aviso(f"{texto}: sobre el {UMBRAL_USO_LLM:.0%} del tope diario")
    return texto


def chequeo_front(cliente: httpx.Client) -> str:
    html = pedir(cliente, "GET", "/").text
    if 'src="js/inicio.js"' not in html:
        raise Falla("la página no trae el script principal js/inicio.js")
    return f"{len(html)} bytes, carga js/inicio.js"


# --- Estudio (pasos 01–06) -----------------------------------------------------------------

def ruta_lic(lic: str, resto: str = "") -> str:
    return f"/api/estudio/licitaciones/{lic}{resto}"


def chequeo_listado(cliente: httpx.Client) -> str:
    ids = [x["id"] for x in json_de(cliente, "/api/estudio/licitaciones")]
    faltan = [lic for lic in LICITACIONES if lic not in ids]
    if faltan:
        raise Falla(f"faltan {faltan}; hay {ids}")
    return ", ".join(ids)


def chequeo_licitacion(cliente: httpx.Client, lic: str) -> str:
    d = json_de(cliente, ruta_lic(lic))
    uf = d.get("uf_del_dia") or {}
    texto = f"{d.get('n_cotizaciones')} cotizaciones · UF {uf.get('valor_clp')} ({uf.get('fecha')})"
    if uf.get("ficticio", True):
        raise Aviso(f"{texto}: UF ficticia (de respaldo), mindicador.cl no respondió")
    return texto


def chequeo_hallazgos(cliente: httpx.Client, lic: str) -> str:
    hallazgos = json_de(cliente, ruta_lic(lic, "/hallazgos"))
    if not hallazgos:
        raise Falla("sin hallazgos")
    return f"{len(hallazgos)} hallazgos ({resumen_estados(hallazgos)})"


def resumen_estados(hallazgos: list[dict]) -> str:
    conteo: dict[str, int] = {}
    for h in hallazgos:
        conteo = {**conteo, h["estado"]: conteo.get(h["estado"], 0) + 1}
    return ", ".join(f"{n} {estado}" for estado, n in sorted(conteo.items()))


def chequeo_ranking(cliente: httpx.Client, lic: str, preset: str) -> str:
    """El más barato en papel no debe quedar 1° en el ranking final (la tesis de la demo)."""
    oferentes = json_de(cliente, ruta_lic(lic, "/ranking"), params={"preset": preset})["oferentes"]
    if not oferentes:
        raise Falla("ranking vacío")
    primero = min(oferentes, key=lambda o: o["posicion"])
    barato = min(oferentes, key=lambda o: o["posicion_por_precio"])
    texto = f"1° {primero['oferente_corto']} · más barato en papel {barato['oferente_corto']} queda {barato['posicion']}°"
    if barato["oferente"] == primero["oferente"]:  # datos reales: puede pasar
        raise Aviso(f"{texto}: el más barato en papel salió 1°")
    return texto


def chequeo_cuadro(cliente: httpx.Client, lic: str) -> str:
    resp = pedir(cliente, "GET", ruta_lic(lic, "/cuadro.xlsx"))
    tipo = resp.headers.get("content-type", "")
    if not tipo.startswith(MIME_XLSX) or not resp.content.startswith(b"PK"):
        raise Falla(f"no es un Excel: content-type {tipo}")
    return f"{len(resp.content)} bytes"


def chequeo_agente(cliente: httpx.Client, lic: str) -> str:
    resp = cliente.get(ruta_lic(lic, "/agente"))
    if resp.status_code == 404:
        raise Aviso("sin corrida guardada (se corre con POST o subiendo una cotización)")
    if resp.status_code != 200:
        raise Falla(f"GET agente -> {resp.status_code}: {resp.text[:160]}")
    d = resp.json()
    return (f"{d.get('terminado_por')} · {len(d.get('pasos', []))} pasos · "
            f"{d.get('proveedor')} {d.get('modelo')} · {d.get('creada_en')}")


def chequeo_precios_publicos(cliente: httpx.Client) -> str:
    codigos = json_de(cliente, "/api/estudio/precios-publicos")["codigos"]
    if not codigos:
        raise Falla("sin códigos con precios públicos")
    ref = json_de(cliente, f"/api/estudio/precios-publicos/{codigos[0]}")
    return f"{len(codigos)} códigos · {codigos[0]} con {len(ref.get('fuentes', []))} fuentes"


# --- CAD (pasos 07–10) ---------------------------------------------------------------------

def chequeo_cad_catalogo(cliente: httpx.Client) -> str:
    vits = [v["id"] for v in json_de(cliente, "/api/cad/vit")]
    lotes = [x["id"] for x in json_de(cliente, "/api/cad/lotes")]
    if CAD_VIT not in vits or CAD_LOTE not in lotes:
        raise Falla(f"falta la VIT {CAD_VIT} o el lote {CAD_LOTE}")
    return f"{len(vits)} VIT · {len(lotes)} lotes"


def chequeo_cad_verificar(cliente: httpx.Client) -> str:
    cuerpo = {"vit": CAD_VIT, "lote": CAD_LOTE, "svg": False}
    d = pedir(cliente, "POST", "/api/cad/verificar", json=cuerpo).json()
    if d.get("veredicto") != "cabe":
        raise Falla(f"veredicto {d.get('veredicto')!r}, esperaba 'cabe'")
    return f"{CAD_VIT} en {CAD_LOTE}: cabe · {len(d.get('chequeos', []))} chequeos"


def chequeo_cad_svg(cliente: httpx.Client) -> str:
    resp = pedir(cliente, "GET", "/api/cad/svg", params={"vit": CAD_VIT, "lote": CAD_LOTE})
    if "image/svg+xml" not in resp.headers.get("content-type", "") or "<svg" not in resp.text:
        raise Falla(f"no es un SVG: {resp.headers.get('content-type')}")
    return f"{len(resp.content)} bytes"


# --- Escritura (opcional) ------------------------------------------------------------------

def chequeo_subida(cliente: httpx.Client, estado: dict) -> str:
    archivos = {"archivo": (CSV_EJEMPLO.name, CSV_EJEMPLO.read_bytes(), "text/csv")}
    d = pedir(cliente, "POST", ruta_lic(LICITACION_ESCRITURA, "/cotizaciones"),
              files=archivos, data={"oferente": OFERENTE_EJEMPLO}).json()
    nuevos = d.get("hallazgos_nuevos") or []
    if not nuevos:
        raise Falla(f"la subida no generó hallazgos ({d.get('partidas_leidas')} partidas leídas)")
    estado["hallazgo"] = nuevos[0]["id"]
    return f"{d.get('partidas_leidas')} partidas · {len(nuevos)} hallazgos nuevos"


def chequeo_decision(cliente: httpx.Client, estado: dict) -> str:
    hid = estado.get("hallazgo")
    if not hid:
        raise Falla("no hay hallazgo nuevo que decidir (falló la subida)")
    pedir(cliente, "POST", f"/api/estudio/hallazgos/{hid}/decision", json={"decision": "confirmar"})
    hallazgos = json_de(cliente, ruta_lic(LICITACION_ESCRITURA, "/hallazgos"))
    decidido = next((h for h in hallazgos if h["id"] == hid), None)
    if decidido is None or decidido["estado"] != "confirmada":
        raise Falla(f"el hallazgo {hid} no quedó confirmado")
    return f"confirmado {hid}"


def chequeo_reinicio(cliente: httpx.Client) -> str:
    pedir(cliente, "POST", ruta_lic(LICITACION_ESCRITURA, "/reiniciar-demo"),
          params={"punto": "inicial"})
    d = json_de(cliente, ruta_lic(LICITACION_ESCRITURA))
    hallazgos = json_de(cliente, ruta_lic(LICITACION_ESCRITURA, "/hallazgos"))
    decididos = [h["id"] for h in hallazgos if h["estado"] != "pendiente"]
    if d.get("n_cotizaciones") != COTIZACIONES_BASE or decididos:
        raise Falla(f"quedó sucia: {d.get('n_cotizaciones')} cotizaciones, {len(decididos)} hallazgos decididos")
    return f"{COTIZACIONES_BASE} cotizaciones · {len(hallazgos)} hallazgos pendientes"


# --- Orquestación --------------------------------------------------------------------------

def chequeos_lectura(c: httpx.Client) -> list[tuple[str, Callable[[], str]]]:
    lista = [("salud", lambda: chequeo_salud(c)),
             ("salud: uso del modelo hoy", lambda: chequeo_uso_llm(c)),
             ("front /", lambda: chequeo_front(c)),
             ("estudio: listado de licitaciones", lambda: chequeo_listado(c))]
    for lic in LICITACIONES:
        lista += [(f"{lic}: licitación y UF", lambda lic=lic: chequeo_licitacion(c, lic)),
                  (f"{lic}: hallazgos", lambda lic=lic: chequeo_hallazgos(c, lic))]
        lista += [(f"{lic}: ranking {p}", lambda lic=lic, p=p: chequeo_ranking(c, lic, p)) for p in PRESETS]
        lista += [(f"{lic}: cuadro.xlsx", lambda lic=lic: chequeo_cuadro(c, lic)),
                  (f"{lic}: agente (corrida guardada)", lambda lic=lic: chequeo_agente(c, lic))]
    return lista + [("estudio: precios públicos", lambda: chequeo_precios_publicos(c)),
                    ("cad: VIT y lotes", lambda: chequeo_cad_catalogo(c)),
                    ("cad: verificar lote de ejemplo", lambda: chequeo_cad_verificar(c)),
                    ("cad: svg", lambda: chequeo_cad_svg(c))]


def chequeos_escritura(c: httpx.Client) -> list[tuple[str, Callable[[], str]]]:
    estado: dict = {}
    return [(f"escritura: subir cotización de {OFERENTE_EJEMPLO}", lambda: chequeo_subida(c, estado)),
            ("escritura: decidir un hallazgo", lambda: chequeo_decision(c, estado)),
            (f"escritura: reiniciar {LICITACION_ESCRITURA}", lambda: chequeo_reinicio(c))]


def imprimir_resumen(resultados: list[Resultado], total_s: float) -> None:
    cuenta = {e: sum(r.estado == e for r in resultados) for e in (OK, AVISO, FALLA)}
    print(f"\nResumen: {ICONO[OK]} {cuenta[OK]}  {ICONO[AVISO]}{cuenta[AVISO]}  "
          f"{ICONO[FALLA]} {cuenta[FALLA]}  en {total_s:.1f}s")
    for r in resultados:
        if r.estado != OK:
            print(f"  {ICONO[r.estado]} {r.nombre}: {r.detalle}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Prueba de humo de Brickies")
    parser.add_argument("url", nargs="?", default=URL_PRODUCCION, help=f"base (default {URL_PRODUCCION})")
    parser.add_argument("--escritura", action="store_true",
                        help=f"sube una cotización a {LICITACION_ESCRITURA}, decide un hallazgo y reinicia "
                             "(gasta una corrida del modelo)")
    args = parser.parse_args(argv)
    base = args.url.rstrip("/")
    print(f"Prueba de humo contra {base}" + (" (con escritura)" if args.escritura else " (solo lectura)"))
    if args.escritura:
        print(f"⚠️  --escritura modifica {LICITACION_ESCRITURA} y gasta una corrida del modelo; "
              "al final la reinicia.")
    inicio = time.perf_counter()
    with httpx.Client(base_url=base, timeout=TIMEOUT_S, follow_redirects=True) as cliente:
        chequeos = chequeos_lectura(cliente) + (chequeos_escritura(cliente) if args.escritura else [])
        resultados = [correr(*chequeos[0])]
        if resultados[0].detalle.startswith("error de red"):
            print("La API no responde: se omiten los demás chequeos.")
        else:
            resultados += [correr(nombre, fn) for nombre, fn in chequeos[1:]]
    imprimir_resumen(resultados, time.perf_counter() - inicio)
    return 1 if any(r.estado == FALLA for r in resultados) else 0


if __name__ == "__main__":
    sys.exit(main())
