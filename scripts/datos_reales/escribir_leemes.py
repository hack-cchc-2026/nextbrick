"""Escribe el LEEME.md de cada licitación real y el índice `estudio/ejemplos/reales/LEEME.md`
a partir de `fuente.json`, `resultado.json` y `notas.json` (las observaciones escritas a mano).

Uso: python -I escribir_leemes.py
"""
import csv
import json
from collections import Counter
from pathlib import Path

csv.field_size_limit(10**9)
AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1] / "estudio" / "ejemplos" / "reales"


def pesos(x: float | None) -> str:
    return "—" if x is None else f"${x:,.0f}".replace(",", ".")


def adjudicado_por_oferente(carpeta: Path) -> dict[str, float]:
    montos: Counter = Counter()
    with open(carpeta / "fuente-datos-abiertos.csv", encoding="utf-8", newline="") as fh:
        for f in csv.DictReader(fh, delimiter=";"):
            try:
                v = float((f["MontoLineaAdjudica"] or "0").replace(",", "."))
            except ValueError:
                continue
            if v > 0 and f["Oferta seleccionada"] == "Seleccionada":
                montos[f["RazonSocialProveedor"] or f["NombreProveedor"]] += v
    return dict(montos)


def fila_cotizacion(o: dict, r: dict | None, nota: str) -> str:
    if r is None:
        prueba = "no probada"
    elif r.get("http") != 200:
        prueba = f"**HTTP {r.get('http')}**: {str(r.get('error'))[:160]}"
    else:
        tipos = ", ".join(f"{k} {v}" for k, v in (r.get("hallazgos_nuevos_por_tipo") or {}).items()) or "ninguno"
        avisos = len(r.get("avisos_lectura") or [])
        prueba = f"leyó {r.get('partidas_leidas')} de {o['lineas_ofertadas']}; hallazgos al subir: {tipos}" + (
            f"; {avisos} avisos de lectura" if avisos else "")
    rut = o["rut"] if not o["anonimizado"] else "XX.XXX.XXX-X"
    return (f"| `{o['archivo']}` | {o['oferente']} ({rut}) | {o['lineas_ofertadas']}/{o['lineas_licitacion']} | "
            f"{pesos(o['total_ofertado'])} | {'sí' if o['lineas_adjudicadas'] else 'no'} | {nota} | {prueba} |")


def leeme_licitacion(carpeta: Path, nota: dict) -> str:
    f = json.loads((carpeta / "fuente.json").read_text(encoding="utf-8"))
    res_ruta = carpeta / "resultado.json"
    res = json.loads(res_ruta.read_text(encoding="utf-8")) if res_ruta.exists() else {}
    por_archivo = {c["archivo"]: c for c in res.get("cotizaciones", [])}
    adj = adjudicado_por_oferente(carpeta)
    notas_of = nota.get("ofertas", {})
    lineas = [
        f"# {f['id_licitacion']} · {f['nombre']}",
        "",
        f"{nota.get('resumen', '')}",
        "",
        f"- **Organismo:** {f['organismo']} ({f['unidad_compra']}), {f['comuna']}, {f['region']}.",
        f"- **Tipo:** {f['tipo']} · moneda {f['moneda']} · {f['lineas']} líneas · "
        f"monto estimado total {pesos(f['monto_estimado_total'])} "
        f"({'publicado' if f['monto_estimado_visible'] else 'no visible en la ficha'}).",
        f"- **Fechas:** publicada {f['fecha_publicacion'][:10]}, cierre {f['fecha_cierre'][:10]}, "
        f"adjudicada {f['fecha_adjudicacion'][:10]}.",
        f"- **Adjudicado (suma de líneas, datos abiertos):** "
        + ("; ".join(f"{k} {pesos(v)}" for k, v in sorted(adj.items(), key=lambda x: -x[1])) or "—") + ".",
        f"- **Ficha:** {f['url_ficha']}",
        "",
        "## De dónde sale cada archivo",
        "",
        f"- `fuente-datos-abiertos.csv`: filas de esta licitación copiadas tal cual del archivo masivo de "
        f"datos abiertos de ChileCompra `{f['archivo_mensual']}` ({f['url_archivo_masivo']}, descargado el "
        f"{f['fecha_descarga']}). Una fila por línea y oferente. Los oferentes persona natural y las empresas con nombre de persona (EIRL y similares) van anonimizados "
        f"({f['oferentes_anonimizados']}).",
        "- `itemizado.csv` y `catalogo.csv`: las líneas que publicó el mandante (descripción, unidad, cantidad), "
        "convertidas con `scripts/datos_reales/armar_licitacion_1.py`. Código propio `NB-RL-L<n>-<línea>` "
        "(«RL» = real). Las unidades sin equivalente NextBrick (tineta, galón, caja…) quedan como `un` y la unidad "
        "original va entre corchetes al final de la descripción.",
        "- `cot-*`: la oferta de cada oferente **reconstruida** desde esas filas: ítem = número de línea, "
        "descripción del mandante, cantidad ofertada, P.U., total y la descripción que escribió el oferente en el "
        "portal. Las cifras son las reales; el formato del archivo (xlsx o csv alternados) es nuestro.",
        "- No hay `presupuesto.csv`: los datos abiertos solo traen el monto estimado total, no el P.U. por partida "
        "del mandante, y los adjuntos de la ficha (bases, presupuesto oficial) están detrás de un reCAPTCHA.",
        "",
        "## Ofertas",
        "",
        "| Archivo | Oferente | Líneas | Total ofertado (neto declarado) | Adjudicado | Qué tiene | Qué pasó al subirla |",
        "|---|---|---|---|---|---|---|",
    ]
    lineas += [fila_cotizacion(o, por_archivo.get(o["archivo"]), notas_of.get(o["archivo"], ""))
               for o in f["ofertas"]]
    if res:
        h = res.get("hallazgos", {})
        tipos = ", ".join(f"{k}: {v}" for k, v in (h.get("por_tipo") or {}).items()) or "ninguno"
        cre = res.get("creacion", {})
        lineas += [
            "",
            "## Prueba contra el backend local",
            "",
            f"Backend en memoria, sin presupuesto ni histórico cargados, el {res.get('fecha_prueba', '')[:10]}. "
            f"Catálogo: {res.get('catalogo', {}).get('agregadas')} partidas agregadas. Itemizado: "
            f"{cre.get('partidas')} partidas, {cre.get('partidas_dudosas')} dudosas. "
            f"Hallazgos vigentes al final: {h.get('total', 0)} ({tipos}). Detalle en `resultado.json`.",
        ]
        if nota.get("prueba"):
            lineas += ["", nota["prueba"]]
    return "\n".join(lineas) + "\n"


def indice(carpetas: list[Path], notas: dict) -> str:
    filas = []
    tot_of = 0
    for c in carpetas:
        f = json.loads((c / "fuente.json").read_text(encoding="utf-8"))
        tot_of += len(f["ofertas"])
        completas = sum(1 for o in f["ofertas"] if o["lineas_ofertadas"] == f["lineas"])
        filas.append(f"| [{f['id_licitacion']}]({f['id_licitacion']}/LEEME.md) | {f['nombre'][:70]} | "
                     f"{f['organismo'][:45]} | {f['region_codigo']} | {f['lineas']} | {len(f['ofertas'])} "
                     f"({completas} completas) | {f['fecha_adjudicacion'][:10]} | "
                     f"{notas.get(f['id_licitacion'], {}).get('corto', '')} |")
    cuerpo = (AQUI / "indice_cabecera.md").read_text(encoding="utf-8")
    return cuerpo.replace("{{N_LIC}}", str(len(carpetas))).replace("{{N_OF}}", str(tot_of)).replace(
        "{{TABLA}}", "\n".join(filas))


def main() -> None:
    notas = json.loads((AQUI / "notas.json").read_text(encoding="utf-8"))
    # solo las licitaciones de esta rama (las de notas.json): la carpeta es compartida con otras ramas
    carpetas = sorted(RAIZ / i for i in notas if (RAIZ / i / "fuente.json").exists())
    for c in carpetas:
        (c / "LEEME.md").write_text(leeme_licitacion(c, notas.get(c.name, {})), encoding="utf-8")
    (RAIZ / "LEEME-1.md").write_text(indice(carpetas, notas), encoding="utf-8")


if __name__ == "__main__":
    main()
