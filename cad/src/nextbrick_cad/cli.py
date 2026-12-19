"""Línea de comandos: `uv run nextbrick-cad <comando> ...`.

    nextbrick-cad verificar --vit ID --lote ID --salida DIR [--regimen general|art_6_2_9|ambos] [--licitacion ID]
    nextbrick-cad comparar --vit ID [--lotes a,b] [--regimen ...] [--licitacion ID [--preset P]] [--json]
    nextbrick-cad inicio --licitacion ID [--preset P] [--vit ID] [--json]   (cómo abre Cady para esa licitación)
    nextbrick-cad buscar-zonas --vit ID (--superficie M2 | --frente M --fondo M) [--regimen ...]
    nextbrick-cad verificar-dxf ARCHIVO.dxf [--salida DIR]
    nextbrick-cad sugerir --vit ID --lote ID [--regimen ...] [-n 5] [--licitacion ID] [--json]
    nextbrick-cad casos [--archivo casos.json] [--json]       (sale con 1 si algún caso difiere)
    nextbrick-cad demo [--salida cad/demo/salida]             (galería HTML autocontenida)
    nextbrick-cad recorrido [--salida cad/demo/salida]        (recorrido guiado y animado, para presentar)
    nextbrick-cad ejemplos [--salida cad/ejemplos]            (respuestas reales de la API + LEEME.md)
    nextbrick-cad listar

`--licitacion` (id del estudio, pasos 01–06) y `--preset` usan la región, la UF, los pesos y los precios de esa
licitación (ver licitacion.py): el estudio en este proceso si está instalado, o NEXTBRICK_CAD_HANDOFF_URL.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from . import licitacion as L
from . import servicios as S
from .comparar import tabla
from .datos import Datos, ErrorDatos
from .dxf import dxf_bytes
from .dxf import verificar_dxf as _verificar_dxf
from .formato import region_txt
from .motor import Evaluacion, EvaluacionAmbos
from .svg import TITULO_CONDICION, dibujar_svg

ICONO = {"cumple": "✓", "no_cumple": "✗", "requiere_complemento": "+", "sin_dato": "?", "por_confirmar": "!"}


def _json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2)


def _resumen(ev: Evaluacion) -> list[str]:
    v = ev.verificacion
    out = [f"[{ev.regimen}] {v.vit.id} en {v.lote.id}: {ev.veredicto}"]
    for c in v.chequeos:
        if c.estado != "cumple":
            out.append(f"  {ICONO.get(c.estado, '·')} {c.titulo}: {c.frase}")
    for c in v.condiciones:
        if c.estado != "cumple":
            out.append(f"  {ICONO.get(c.estado, '·')} {TITULO_CONDICION.get(c.id, c.id)} (art. 6.2.9): {c.frase}")
    if ev.complementos["fichas"]:
        costo = ev.complementos["costo_complementos_uf"]
        out.append(f"  complementos: {', '.join(f['id'] for f in ev.complementos['fichas'])}"
                   f" · {'sin precio' if costo is None else f'{costo} UF'}")
    return out


def _escribir_planos(ev: Evaluacion, salida: Path, sufijo: str = "", contexto: bool = True) -> list[Path]:
    return [S.guardar(dibujar_svg(ev, contexto=contexto), salida, f"plano{sufijo}.svg"),
            S.guardar(dibujar_svg(ev, "isometrica", contexto=contexto), salida, f"plano-iso{sufijo}.svg"),
            S.guardar(dxf_bytes(ev), salida, f"plano{sufijo}.dxf")]


def _con_licitacion(datos: Datos, a: argparse.Namespace):
    """Los datos de siempre o, con --licitacion, los de esa licitación; imprime de cuál y sus avisos."""
    d = L.datos_para(datos, getattr(a, "licitacion", None), getattr(a, "preset", None))
    lic = L.licitacion_de(d)
    if lic is not None and not getattr(a, "json", False):
        print(_linea_licitacion(lic))
        for aviso in lic.avisos:
            print(f"aviso: {aviso}")
    return d


def _linea_licitacion(lic: L.Licitacion) -> str:
    if not lic.encontrada:
        return f"Licitación {lic.id}: no se pudo leer (se usa el traspaso de ejemplo, ficticio)."
    adj = {None: "sin dato de adjudicación", False: "sin adjudicar"}.get(
        lic.adjudicada, f"adjudicada a {lic.adjudicatario or '(sin nombre)'}")
    return (f"Licitación {lic.id} · {lic.nombre or '—'} · región {region_txt(lic.region)} · {lic.comuna or '—'} · "
            f"preset {lic.preset} · {adj} · fuente: {lic.fuente}")


def cmd_verificar(datos: Datos, a: argparse.Namespace) -> int:
    datos = _con_licitacion(datos, a)
    emp = {"x": a.x, "y": a.y, "rotacion_grados": a.rotacion} if a.x is not None and a.y is not None else None
    ev = S.evaluar_ids(datos, a.vit, a.lote, regimen=a.regimen, emplazamiento=emp,
                       modo_distanciamiento=a.modo_distanciamiento, incluir_verdes=a.incluir_verdes)
    salida = Path(a.salida)
    escritos = [S.guardar(_json(S.resultado(ev, datos=datos)), salida, "resultado.json")]
    if isinstance(ev, EvaluacionAmbos):
        for reg in ("general", "art_6_2_9"):
            escritos += _escribir_planos(getattr(ev, reg), salida, f"-{reg}", a.contexto)
        lineas = _resumen(ev.general) + _resumen(ev.art_6_2_9) + [ev.comparacion]
    else:
        escritos += _escribir_planos(ev, salida, contexto=a.contexto)
        lineas = _resumen(ev)
    print("\n".join(lineas))
    print("\nArchivos:\n" + "\n".join(f"  {p}" for p in escritos))
    return 0


def cmd_comparar(datos: Datos, a: argparse.Namespace) -> int:
    datos = _con_licitacion(datos, a)
    lotes = [x.strip() for x in a.lotes.split(",")] if a.lotes else None
    res = S.comparar_lotes(datos, a.vit, lotes, regimen=a.regimen, modo_distanciamiento=a.modo_distanciamiento)
    print(_json(res) if a.json else tabla(res))
    return 0


def cmd_buscar_zonas(datos: Datos, a: argparse.Namespace) -> int:
    res = S.buscar_zonas(datos, a.vit, regimen=a.regimen, superficie_m2=a.superficie, frente_m=a.frente,
                         fondo_m=a.fondo, ancho_calle_m=a.ancho_calle, comuna=a.comuna, incluir_no_cabe=a.incluir_no_cabe)
    if a.json:
        print(_json(res))
        return 0
    ls = res["lote_supuesto"]
    print(f"VIT {res['vit']} · régimen {res['regimen']} · lote supuesto {ls['frente_m']} × {ls['fondo_m']} m "
          f"({ls['superficie_m2']} m²) · {res['zonas_revisadas']} zonas revisadas, {len(res['resultados'])} en la lista")
    for f in res["resultados"]:
        det = ", ".join(f["no_cumple"]) or ", ".join(f["fichas"]) or (
            "sin dato: " + ", ".join(f["sin_dato"]) if f["sin_dato"] else "")
        print(f"  {f['semaforo']:<9} {f['comuna'] or '':<16} {f['zona'] or '':<12} {f['veredicto']:<28} {det}")
    return 0


def cmd_verificar_dxf(datos: Datos, a: argparse.Namespace) -> int:
    ev = _verificar_dxf(datos, Path(a.archivo), vit_id=a.vit, lote_id=a.lote, regimen=a.regimen)
    print("\n".join(_resumen(ev)))
    if a.salida:
        salida = Path(a.salida)
        escritos = [S.guardar(_json(S.resultado(ev)), salida, "resultado.json"),
                    S.guardar(dibujar_svg(ev), salida, "plano.svg")]
        print("\nArchivos:\n" + "\n".join(f"  {p}" for p in escritos))
    return 0


def cmd_sugerir(datos: Datos, a: argparse.Namespace) -> int:
    datos = _con_licitacion(datos, a)
    res = S.sugerir_emplazamientos(datos, a.vit, a.lote, regimen=a.regimen, n=a.n,
                                   modo_distanciamiento=a.modo_distanciamiento)
    if a.json:
        print(_json(res))
        return 0
    for r in ([res["general"], res["art_6_2_9"]] if a.regimen == "ambos" else [res]):
        print(f"[{r['regimen']}] {r['vit']} en {r['lote']} · sin emplazamiento: {r['veredicto_automatico']} · "
              f"{r['revisadas']} posiciones revisadas")
        for sg in r["sugerencias"]:
            e = sg["emplazamiento"]
            print(f"  {sg['rango']}. {sg['veredicto']:<27} x={e['x']:.2f} y={e['y']:.2f} giro={e['rotacion_grados']:.1f}°  "
                  f"{sg['descripcion']}")
        if r["nota"]:
            print(f"  {r['nota']}")
    print("\nPara ver una: nextbrick-cad verificar --vit … --lote … --x X --y Y --rotacion GIRO --salida DIR")
    return 0


def cmd_inicio(datos: Datos, a: argparse.Namespace) -> int:
    res = L.inicio(datos, a.licitacion, a.preset, vit=a.vit, regimen=a.regimen)
    if a.json:
        print(_json(res))
        return 0
    li, lo = res["licitacion"], res["lotes"]
    if li["encontrada"]:
        print(f"Licitación {li['id']} · {li['nombre'] or '—'} ({li['obra'] or '—'}) · región "
              f"{li['region'] or '—'} {li['region_nombre'] or ''} · {li['comuna'] or '—'} · preset {li['preset']} · "
              f"fuente: {li['fuente']}")
    else:
        print(f"Licitación {li['id']}: no se pudo leer (se usa el traspaso de ejemplo, ficticio).")
    print(f"  {li['adjudicacion_frase']}")
    print(f"  {res['relacion']['frase']}")
    print(f"  {res['proyecto_tipo']['frase']}")
    if res["uf_del_dia"]:
        print(f"  {res['uf_del_dia']['frase']}")
    print(f"  Pesos ({res['pesos']['fuente']}): " + ", ".join(f"{k} {v:g}" for k, v in res["pesos"]["valores"].items()))
    print(f"  Precios: {res['fuente_precios']['frase']}")
    print(f"  Lotes: {lo['mensaje']}")
    for f in lo["candidatos"]:
        costo = "—" if f["costo_complementos_uf"] is None else f"{f['costo_complementos_uf']:g} UF"
        print(f"    {f['posicion']:>2}. {f['lote']:<20} región {f['region_codigo']} {f['semaforo']:<9} "
              f"puntaje {f['puntaje']:g} · complementos {costo}" + (" · fuera de la región" if f["fuera_de_region"] else ""))
    for aviso in res["avisos"]:
        print(f"aviso: {aviso}")
    return 0


def cmd_casos(datos: Datos, a: argparse.Namespace) -> int:
    from .casos import correr_casos, tabla_casos

    try:
        res = correr_casos(datos, a.archivo, ids=a.caso or None)
    except FileNotFoundError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(_json(res) if a.json else tabla_casos(res))
    return 0 if res["difieren"] == 0 and res["errores"] == 0 else 1


def _junto_a_datos(datos: Datos, *partes: str) -> Path:
    return Path(datos.raiz).parent.joinpath(*partes)


def cmd_demo(datos: Datos, a: argparse.Namespace) -> int:
    from .galeria import generar_demo

    salida = Path(a.salida) if a.salida else _junto_a_datos(datos, "demo", "salida")
    generar_demo(datos, salida)
    print(f"Galería: {(salida / 'index.html').resolve()}")
    print("Ábrala en el navegador (no necesita internet ni servidor).")
    _aviso_match(salida)
    return 0


def _aviso_match(salida: Path) -> None:
    """La galería y el recorrido enlazan a match.html (al lado): si falta, se dice cómo generarla."""
    if not (salida / "match.html").exists():
        print("El enlace «¿En qué lote cabe esta casa?» abre match.html: genérela con `uv run nextbrick-cad match`.")


def cmd_recorrido(datos: Datos, a: argparse.Namespace) -> int:
    from .recorrido import generar_recorrido

    salida = Path(a.salida) if a.salida else _junto_a_datos(datos, "demo", "salida")
    html = generar_recorrido(datos, salida)
    ruta = (salida / "recorrido.html").resolve()
    print(f"Recorrido: {ruta} ({len(html.encode('utf-8')) / 1e6:.1f} MB)")
    print("Ábralo en el navegador (no necesita internet ni servidor). Siguiente: → o espacio · Anterior: ← · R: desde el inicio.")
    _aviso_match(salida)
    return 0


def cmd_match(datos: Datos, a: argparse.Namespace) -> int:
    from .match import generar_match

    salida = Path(a.salida) if a.salida else _junto_a_datos(datos, "demo", "salida")
    html = generar_match(datos, salida)
    ruta = (salida / "match.html").resolve()
    print(f"Match casa ↔ lote: {ruta} ({len(html.encode('utf-8')) / 1e6:.1f} MB)")
    print("Ábralo en el navegador (sin internet ni servidor). Para mover la casa, ábralo desde la API: /api/cad/match")
    return 0


def cmd_ejemplos(datos: Datos, a: argparse.Namespace) -> int:
    from .ejemplos import generar_ejemplos

    salida = Path(a.salida) if a.salida else _junto_a_datos(datos, "ejemplos")
    for p in generar_ejemplos(datos, salida, vit=a.vit, lote=a.lote):
        print(f"  {p}")
    return 0


def cmd_listar(datos: Datos, a: argparse.Namespace) -> int:
    if a.json:
        print(_json({"vit": S.listar_vit(datos), "lotes": S.listar_lotes(datos), "datos": datos.resumen()}))
        return 0
    print(f"Datos: {datos.raiz}")
    print("VIT:")
    for v in S.listar_vit(datos):
        print(f"  {v['id']:<32} {v['pisos']} pisos · {v['altura_total_m']} m · huella {v['huella_m'][0]} × {v['huella_m'][1]} m · {v['nombre']}")
    print("Lotes:")
    for lo in S.listar_lotes(datos):
        print(f"  {lo['id']:<20} {lo['comuna'] or '':<16} zona {lo['zona'] or '—':<10} {lo['nombre'] or ''}")
    for aviso in datos.avisos:
        print(f"aviso: {aviso}")
    return 0


def _si_no(v: str) -> bool:
    v = v.strip().lower()
    if v in ("true", "si", "sí", "1", "yes"):
        return True
    if v in ("false", "no", "0"):
        return False
    raise argparse.ArgumentTypeError(f"use true o false, no «{v}»")


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="nextbrick-cad", description="VIT en el lote: ¿cabe esta vivienda en este lote?")
    p.add_argument("--datos", help="carpeta de datos (por omisión NEXTBRICK_CAD_DATA o cad/data)")
    sub = p.add_subparsers(dest="comando", required=True)

    def licitacion(sp: argparse.ArgumentParser, requerida: bool = False) -> None:
        sp.add_argument("--licitacion", required=requerida,
                        help="id de la licitación del estudio (pasos 01–06): usa su región, UF, pesos y precios")
        sp.add_argument("--preset", help="criterio de los pesos en el estudio (por omisión equilibrado)")

    def regimen(sp: argparse.ArgumentParser, ambos: bool = True) -> None:
        sp.add_argument("--regimen", default="general", choices=S.REGIMENES_TODOS if ambos else S.REGIMENES_TODOS[:-1],
                        help="general = plan regulador + OGUC; art_6_2_9 = densificación predial; ambos")

    sp = sub.add_parser("verificar", help="verifica una VIT en un lote y escribe resultado.json, plano.svg y plano.dxf")
    sp.add_argument("--vit", required=True)
    sp.add_argument("--lote", required=True)
    sp.add_argument("--salida", required=True, help="carpeta donde escribir los archivos")
    regimen(sp)
    sp.add_argument("--x", type=float, help="emplazamiento manual: x del (0,0) de la huella en el lote (m)")
    sp.add_argument("--y", type=float, help="emplazamiento manual: y del (0,0) de la huella en el lote (m)")
    sp.add_argument("--rotacion", type=float, default=0.0, help="emplazamiento manual: giro antihorario (grados)")
    sp.add_argument("--modo-distanciamiento", default="por_fachada", choices=["por_fachada", "conservador"])
    sp.add_argument("--incluir-verdes", action="store_true", help="agrega las alternativas más verdes opcionales")
    sp.add_argument("--contexto", type=_si_no, default=True, metavar="true|false",
                    help="dibujar de fondo el entorno de OpenStreetMap (por omisión true; solo visual)")
    licitacion(sp)
    sp.set_defaults(fn=cmd_verificar)

    sp = sub.add_parser("comparar", help="la misma VIT en varios lotes, con semáforo y puntaje")
    sp.add_argument("--vit", required=True)
    sp.add_argument("--lotes", help="ids separados por coma (por omisión, todos)")
    regimen(sp)
    sp.add_argument("--modo-distanciamiento", default="por_fachada", choices=["por_fachada", "conservador"])
    sp.add_argument("--json", action="store_true")
    licitacion(sp)
    sp.set_defaults(fn=cmd_comparar)

    sp = sub.add_parser("buscar-zonas", help="¿en qué zonas cabe esta VIT? (lote rectangular supuesto)")
    sp.add_argument("--vit", required=True)
    sp.add_argument("--superficie", type=float, help="m² del lote (proporción 1:2)")
    sp.add_argument("--frente", type=float)
    sp.add_argument("--fondo", type=float)
    sp.add_argument("--ancho-calle", type=float)
    sp.add_argument("--comuna")
    regimen(sp)
    sp.add_argument("--incluir-no-cabe", action="store_true")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(fn=cmd_buscar_zonas)

    sp = sub.add_parser("verificar-dxf", help="vuelve a verificar un DXF editado en CAD")
    sp.add_argument("archivo")
    sp.add_argument("--vit")
    sp.add_argument("--lote")
    regimen(sp, ambos=False)
    sp.set_defaults(regimen=None)
    sp.add_argument("--salida", help="carpeta para resultado.json y plano.svg")
    sp.set_defaults(fn=cmd_verificar_dxf)

    sp = sub.add_parser("sugerir", help="posiciones distintas donde la VIT cabe, verificadas y ordenadas")
    sp.add_argument("--vit", required=True)
    sp.add_argument("--lote", required=True)
    regimen(sp)
    sp.add_argument("-n", type=int, default=5, help="cuántas posiciones (1 a 20)")
    sp.add_argument("--modo-distanciamiento", default="por_fachada", choices=["por_fachada", "conservador"])
    sp.add_argument("--json", action="store_true")
    licitacion(sp)
    sp.set_defaults(fn=cmd_sugerir)

    sp = sub.add_parser("inicio", help="cómo abre Cady para una licitación: VIT, lotes candidatos, UF, pesos y precios")
    licitacion(sp, requerida=True)
    sp.add_argument("--vit", help="VIT para ordenar los lotes (por omisión, la que propone Cady)")
    regimen(sp)
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(fn=cmd_inicio)

    sp = sub.add_parser("casos", help="casos reales calculados a mano contra el motor (sale con 1 si alguno difiere)")
    sp.add_argument("--archivo", help="por omisión NEXTBRICK_CAD_CASOS o <datos>/casos/casos-reales.json")
    sp.add_argument("--caso", action="append", help="solo este caso (se puede repetir)")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(fn=cmd_casos)

    sp = sub.add_parser("demo", help="galería HTML autocontenida de todas las VIT × lotes")
    sp.add_argument("--salida", help="carpeta (por omisión cad/demo/salida)")
    sp.set_defaults(fn=cmd_demo)

    sp = sub.add_parser("recorrido", help="recorrido guiado y animado (HTML autocontenido) para presentar el motor")
    sp.add_argument("--salida", help="carpeta (por omisión cad/demo/salida)")
    sp.set_defaults(fn=cmd_recorrido)

    sp = sub.add_parser("match", help="¿en qué lote cabe esta casa? página HTML autocontenida (y los DXF)")
    sp.add_argument("--salida", help="carpeta (por omisión, cad/demo/salida)")
    sp.set_defaults(fn=cmd_match)

    sp = sub.add_parser("ejemplos", help="respuestas reales de cada endpoint de la API y LEEME.md")
    sp.add_argument("--salida", help="carpeta (por omisión cad/ejemplos)")
    sp.add_argument("--vit", help="VIT de los ejemplos (por omisión, la primera donde los regímenes difieren)")
    sp.add_argument("--lote", help="lote de los ejemplos")
    sp.set_defaults(fn=cmd_ejemplos)

    sp = sub.add_parser("listar", help="VIT y lotes disponibles")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(fn=cmd_listar)
    return p


def main(argv: list[str] | None = None) -> int:
    a = _parser().parse_args(argv)
    try:
        return a.fn(Datos(a.datos), a)
    except (KeyError, ValueError, ErrorDatos) as e:
        msg = e.args[0] if isinstance(e, KeyError) and e.args else str(e)
        print(f"error: {msg}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
