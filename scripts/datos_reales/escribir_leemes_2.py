"""Escribe el LEEME.md de cada licitación real de la tanda 2 (organismos que no son municipios ni
SERVIU; `numero_en_kit` >= 101) y el índice `estudio/ejemplos/reales/LEEME-2.md`.

Todo sale de `fuente.json`, `fuente-datos-abiertos.csv` y `resultado.json`, con código:
- «Qué tiene» de cada oferta: cobertura de líneas, total frente a la mediana de las ofertas completas y
  las líneas con P.U. a más de 3 veces (o menos de un tercio) de la mediana de los demás oferentes.
- También agrega a `fuente.json` los montos adjudicados por oferente (`adjudicado_por_oferente`).
Las notas escritas a mano (opcionales) van en `notas_2.json`: {id: {"corto", "resumen", "prueba"}}.

Uso: python -I escribir_leemes_2.py
"""
import csv
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path

csv.field_size_limit(10**9)
AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1] / "estudio" / "ejemplos" / "reales"
PRIMER_NUMERO = 101
FACTOR_RARO = 3.0
URL_MASIVO_DOC = "https://datos-abiertos.chilecompra.cl/"


def numero(texto: str | None) -> float:
    try:
        return float((texto or "0").replace(",", "."))
    except ValueError:
        return 0.0


def pesos(x: float | None) -> str:
    return "—" if x is None else f"${x:,.0f}".replace(",", ".")


def leer_filas(carpeta: Path) -> list[dict]:
    with open(carpeta / "fuente-datos-abiertos.csv", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter=";"))


def nombre_oferente(f: dict) -> str:
    return " ".join((f["RazonSocialProveedor"] or f["NombreProveedor"]).split())


def adjudicado_por_oferente(filas: list[dict]) -> dict[str, float]:
    montos: Counter = Counter()
    for f in filas:
        v = numero(f["MontoLineaAdjudica"])
        if v > 0 and f["Oferta seleccionada"] == "Seleccionada":
            montos[nombre_oferente(f)] += v
    return {k: round(v, 2) for k, v in montos.items()}


def precios_por_linea(filas: list[dict]) -> dict[str, dict[str, float]]:
    """{línea: {oferente: P.U.}} solo con P.U. > 0."""
    tabla: dict[str, dict[str, float]] = defaultdict(dict)
    for f in filas:
        pu = numero(f["MontoUnitarioOferta"])
        if pu > 0:
            tabla[f["Correlativo"]].setdefault(nombre_oferente(f), pu)
    return tabla


def lineas_raras(oferente: str, tabla: dict[str, dict[str, float]]) -> list[tuple[str, float]]:
    raras = []
    for linea, precios in tabla.items():
        otros = [v for k, v in precios.items() if k != oferente]
        if oferente not in precios or not otros:
            continue
        ratio = precios[oferente] / statistics.median(otros)
        if ratio >= FACTOR_RARO or ratio <= 1 / FACTOR_RARO:
            raras.append((linea, ratio))
    return sorted(raras, key=lambda x: -max(x[1], 1 / x[1]))


def nota_oferta(o: dict, mediana_total: float | None, tabla: dict) -> str:
    partes = []
    if o["lineas_ofertadas"] < o["lineas_licitacion"]:
        partes.append(f"oferta {o['lineas_ofertadas']} de {o['lineas_licitacion']} líneas (omite el resto)")
    if mediana_total and o["lineas_ofertadas"] == o["lineas_licitacion"]:
        r = o["total_ofertado"] / mediana_total
        if abs(r - 1) >= 0.25:
            partes.append(f"total {r:.2f}x la mediana de las ofertas completas")
    raras = lineas_raras(o["oferente"], tabla)
    if raras:
        top = ", ".join(f"L{l} {r:.1f}x" for l, r in raras[:3])
        partes.append(f"{len(raras)} líneas con P.U. a ≥3x o ≤1/3 de la mediana de los demás ({top})")
    simbolicas = [l for l, p in tabla.items() if p.get(o["oferente"]) == 1]
    if simbolicas:
        partes.append(f"P.U. de $1 (precio simbólico = no oferta esa línea) en {len(simbolicas)} líneas")
    if o["lineas_adjudicadas"]:
        partes.append(f"adjudicada en {len(o['lineas_adjudicadas'])} líneas")
    return "; ".join(partes) or "sin nada llamativo frente a los demás"


def prueba_oferta(r: dict | None, o: dict) -> str:
    if r is None:
        return "no probada"
    if r.get("http") != 200:
        return f"**HTTP {r.get('http')}**: {str(r.get('error'))[:160]}"
    tipos = ", ".join(f"{k} {v}" for k, v in (r.get("hallazgos_nuevos_por_tipo") or {}).items()) or "ninguno"
    avisos = len(r.get("avisos_lectura") or [])
    texto = f"leyó {r.get('partidas_leidas')} de {o['lineas_ofertadas']}; hallazgos al subir: {tipos}"
    return texto + (f"; {avisos} avisos de lectura" if avisos else "")


def mediana_completas(f: dict) -> float | None:
    totales = [o["total_ofertado"] for o in f["ofertas"] if o["lineas_ofertadas"] == f["lineas"]]
    return statistics.median(totales) if totales else None


def cabecera(f: dict, nota: dict, adj: dict[str, float]) -> list[str]:
    return [
        f"# {f['id_licitacion']} · {f['nombre']}",
        "",
        nota.get("resumen", ""),
        "",
        f"- **Organismo:** {f['organismo']} ({f['unidad_compra']}), {f['comuna']}, {f['region']}.",
        f"- **Tipo:** {f['tipo']} · moneda {f['moneda']} · {f['lineas']} líneas · monto estimado total "
        f"{pesos(f['monto_estimado_total'])} "
        f"({'publicado' if f['monto_estimado_visible'] else 'no visible en la ficha'}).",
        f"- **Fechas:** publicada {f['fecha_publicacion'][:10]}, cierre {f['fecha_cierre'][:10]}, "
        f"adjudicada {f['fecha_adjudicacion'][:10]}.",
        "- **Adjudicado (suma de líneas, datos abiertos):** "
        + ("; ".join(f"{k} {pesos(v)}" for k, v in sorted(adj.items(), key=lambda x: -x[1])) or "—") + ".",
        f"- **Ficha:** {f['url_ficha']}",
        "",
        "## De dónde sale cada archivo",
        "",
        f"- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas del archivo masivo de datos abiertos "
        f"de ChileCompra `{f['archivo_mensual']}` ({f['url_archivo_masivo']}, portal {URL_MASIVO_DOC}; "
        f"accedido el {f['fecha_descarga']}). Una fila por línea y oferente. Personas naturales y empresas "
        f"individuales o con nombre de persona van anonimizadas ({f['personas_naturales_anonimizadas']}), sin "
        "su texto libre; correos y teléfonos, borrados.",
        "- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), "
        "con `scripts/datos_reales/armar_licitacion_seguro.py`. Código propio `NB-RL-L<n>-<línea>` («RL» = real). "
        "Unidades sin equivalente quedan como `un` con la original entre corchetes.",
        "- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas (ítem = línea, descripción del "
        "mandante, cantidad ofertada, P.U., total y lo que escribió el oferente). Cifras reales; el formato "
        "(xlsx o csv alternados) es nuestro: los archivos originales de las ofertas están en el «cuadro de "
        "ofertas», que pide iniciar sesión.",
        "- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total.",
        "",
        "## Ofertas",
        "",
        "| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Qué tiene | Qué pasó al subirla |",
        "|---|---|---|---|---|---|",
    ]


def bloque_prueba(res: dict, nota: dict) -> list[str]:
    if not res:
        return []
    h = res.get("hallazgos", {})
    tipos = ", ".join(f"{k}: {v}" for k, v in (h.get("por_tipo") or {}).items()) or "ninguno"
    cre = res.get("creacion", {})
    lineas = ["", "## Prueba contra el backend local", "",
              f"Backend en memoria, sin presupuesto ni histórico, el {res.get('fecha_prueba', '')[:10]}. "
              f"Catálogo: {res.get('catalogo', {}).get('agregadas')} partidas agregadas. Itemizado: "
              f"{cre.get('partidas')} partidas, {cre.get('partidas_dudosas')} dudosas. Hallazgos vigentes al "
              f"final: {h.get('total', 0)} ({tipos}). Detalle en `resultado.json`."]
    if cre.get("http") not in (None, 201):
        lineas += ["", f"**No se pudo crear la licitación** (HTTP {cre.get('http')}): {cre.get('error')}"]
    dudosas = res.get("catalogo", {}).get("dudosas") or 0
    if dudosas:
        lineas += ["", f"**Catálogo:** {dudosas} filas quedaron dudosas al importar (el importador no acepta "
                   "nombres de más de 120 caracteres y estas descripciones reales son más largas); sus "
                   "partidas no quedan en el catálogo y las ofertas las marcan como «código dudoso»."]
    return lineas + (["", nota["prueba"]] if nota.get("prueba") else [])


def leeme(carpeta: Path, nota: dict) -> tuple[str, dict]:
    f = json.loads((carpeta / "fuente.json").read_text(encoding="utf-8"))
    filas = leer_filas(carpeta)
    adj = adjudicado_por_oferente(filas)
    tabla = precios_por_linea(filas)
    res_ruta = carpeta / "resultado.json"
    res = json.loads(res_ruta.read_text(encoding="utf-8")) if res_ruta.exists() else {}
    por_archivo = {c["archivo"]: c for c in res.get("cotizaciones", [])}
    med = mediana_completas(f)
    texto = cabecera(f, nota, adj)
    for o in f["ofertas"]:
        rut = o["rut"] if not o["persona_natural"] else "XX.XXX.XXX-X"
        texto.append(f"| `{o['archivo']}` | {o['oferente']} ({rut}) | {o['lineas_ofertadas']}/{o['lineas_licitacion']}"
                     f" | {pesos(o['total_ofertado'])} | {nota_oferta(o, med, tabla)} | "
                     f"{prueba_oferta(por_archivo.get(o['archivo']), o)} |")
    texto += bloque_prueba(res, nota)
    fuente_nueva = {**f, "adjudicado_por_oferente": adj,
                    "archivos": {"fuente": f["url_archivo_masivo"], "ficha": f["url_ficha"]}}
    return "\n".join(texto) + "\n", fuente_nueva


def corto(f: dict) -> str:
    totales = sorted(o["total_ofertado"] for o in f["ofertas"] if o["lineas_ofertadas"] == f["lineas"])
    incompletas = sum(1 for o in f["ofertas"] if o["lineas_ofertadas"] < f["lineas"])
    partes = []
    if len(totales) >= 2 and totales[0] > 0:
        partes.append(f"brecha de totales {totales[-1] / totales[0]:.1f}x")
    if incompletas:
        partes.append(f"{incompletas} ofertas parciales")
    return ", ".join(partes)


def indice(carpetas: list[Path], notas: dict) -> str:
    filas, tot_of = [], 0
    for c in carpetas:
        f = json.loads((c / "fuente.json").read_text(encoding="utf-8"))
        tot_of += len(f["ofertas"])
        res_ruta = c / "resultado.json"
        res = json.loads(res_ruta.read_text(encoding="utf-8")) if res_ruta.exists() else {}
        hall = res.get("hallazgos", {}).get("total", "—") if res else "—"
        filas.append(f"| [{f['id_licitacion']}]({f['id_licitacion']}/LEEME.md) | {f['nombre'][:60]} | "
                     f"{f['organismo'][:40]} | {f['region_codigo']} | {f['especialidad_asignada']} | {f['lineas']} | "
                     f"{len(f['ofertas'])} | {hall} | {notas.get(f['id_licitacion'], {}).get('corto') or corto(f)} |")
    cuerpo = (AQUI / "indice_cabecera_2.md").read_text(encoding="utf-8")
    return cuerpo.replace("{{N_LIC}}", str(len(carpetas))).replace("{{N_OF}}", str(tot_of)).replace(
        "{{TABLA}}", "\n".join(filas))


def es_tanda_2(p: Path) -> bool:
    ruta = p / "fuente.json"
    return ruta.exists() and json.loads(ruta.read_text(encoding="utf-8")).get("numero_en_kit", 0) >= PRIMER_NUMERO


def main() -> None:
    ruta_notas = AQUI / "notas_2.json"
    notas = json.loads(ruta_notas.read_text(encoding="utf-8")) if ruta_notas.exists() else {}
    carpetas = sorted((p for p in RAIZ.iterdir() if es_tanda_2(p)),
                      key=lambda p: json.loads((p / "fuente.json").read_text(encoding="utf-8"))["numero_en_kit"])
    for c in carpetas:
        texto, fuente = leeme(c, notas.get(c.name, {}))
        (c / "LEEME.md").write_text(texto, encoding="utf-8")
        (c / "fuente.json").write_text(json.dumps(fuente, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (RAIZ / "LEEME-2.md").write_text(indice(carpetas, notas), encoding="utf-8")


if __name__ == "__main__":
    main()
