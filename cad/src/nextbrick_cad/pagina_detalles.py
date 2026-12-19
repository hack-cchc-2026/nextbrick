"""La página de Cady: un detalle del proyecto y sus alternativas más económicas o más ecológicas.

Una página autocontenida (HTML con su CSS y su JS dentro), con el aspecto de la app. Muestra, para uno de los
proyectos de `cad/data/proyectos/`, cada detalle con lo que el proyecto trae hoy y sus alternativas: el corte
dibujado, lo que gana, lo que cuesta, lo que arrastra y la fuente. El arquitecto marca la que elige (queda en su
navegador) y la página lista qué cambia aguas abajo. «Abrir en AutoCAD» le pide al puente local que abra el
proyecto en planta (2D); después, en AutoCAD: NB3DMODE, NBAESTHETIC y NBOPTIMAL.

Los datos salen de `detalles.detalles_de`; aquí solo se dibujan.
"""

from __future__ import annotations

import html
import json
from urllib.parse import quote
from typing import Any

from .detalles import ENFOQUE_TXT, detalles_de, texto_exigencia
from .match import CADY, FUENTES, LOGO
from .proyectos import Proyecto, cargar_proyecto, listar_proyectos

COMANDOS = (("NB3DMODE", "pasa al edificio en 3D"), ("NBAESTHETIC", "pone la versión visual"),
            ("NBOPTIMAL", "muestra las mejores mejoras de material"), ("NB2DMODE", "vuelve a la planta"))
HORMIGON = "#9BA1A8"


def _e(s: object) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def _n(v: float | None, dec: int = 2) -> str:
    return "" if v is None else f"{v:,.{dec}f}".replace(",", "\u2009").replace(".", ",")


# --------------------------------------------------------------------------- los cortes, en SVG

def _rect(x0: float, y0: float, x1: float, y1: float, color: str, clase: str = "") -> str:
    return (f'<rect x="{min(x0, x1):.1f}" y="{min(y0, y1):.1f}" width="{abs(x1 - x0):.1f}" height="{abs(y1 - y0):.1f}" '
            f'fill="{color}"{f" class={chr(34)}{clase}{chr(34)}" if clase else ""}/>')


def _svg_muro(op: dict[str, Any], e_muro: float, e_losa: float) -> str:
    """Corte por la fachada en el encuentro con una losa (milímetros; el exterior a la izquierda)."""
    capas = (op.get("termica") or {}).get("capas") or []
    em, el, arriba, abajo, losa = e_muro * 1000, e_losa * 1000, 520, 430, 560
    x0 = 330   # la cara exterior del hormigón
    p = [f'<path d="M{x0} {-arriba}H{x0 + em}V{-el}H{x0 + em + losa}V0H{x0 + em}V{abajo}H{x0}Z" fill="{HORMIGON}" class="b" transform="translate(0,{arriba})"/>']
    T = lambda y: y + arriba   # noqa: E731 - y = 0 en la cara de abajo de la losa... se dibuja con la losa entre -el y 0
    xi, xe = x0 + em, x0
    for c in reversed([c for c in capas if c["lado"] == "interior"]):
        for y0, y1 in ((-arriba, -el), (0, abajo)):
            p.append(_rect(xi, T(y0), xi + c["mm"], T(y1), c["color"] or "#ddd", "b"))
        xi += c["mm"]
    for c in [c for c in capas if c["lado"] == "exterior"]:
        p.append(_rect(xe - c["mm"], T(-arriba), xe, T(abajo), c["color"] or "#ddd", "b n" if c["nuevo"] else "b"))
        xe -= c["mm"]
    for c in [c for c in capas if c["lado"] == "canto"]:
        p.append(_rect(x0 - c["mm"], T(-el - 100), x0, T(100), c["color"] or "#ddd", "b n"))
    t = op.get("termica") or {}
    if op.get("canto") == "expuesto":
        y = T(-el / 2)
        p.append(f'<path d="M{x0 + em + 420} {y}H{x0 - 250}m70 -45l-70 45l70 45" class="f"/>')
        if t.get("u_canto") is not None:
            p.append(f'<text x="{xi + 30:.0f}" y="{T(90)}" class="tf">Puente térmico · U {_n(t["u_canto"])}</text>')
    elif op.get("canto") in ("cubierto", "banda"):
        p.append(f'<text x="{xi + 30:.0f}" y="{T(90)}" class="tn">Canto de losa cubierto</text>')
    p.append(f'<text x="{x0 - 190}" y="46" class="tx">EXT</text><text x="{x0 + em + 330}" y="46" class="tx">INT</text>')
    return f'<svg viewBox="0 0 1180 {arriba + abajo}" class="corte" role="img" aria-label="Corte del muro en el encuentro con la losa">{"".join(p)}</svg>'


def _svg_capas(op: dict[str, Any]) -> str:
    capas = (op.get("termica") or {}).get("capas") or []
    p, y = ['<path d="M90 100H1090" stroke="#3C434B" stroke-width="14"/>', '<text x="590" y="60" class="tx" text-anchor="middle">EXT</text>'], 107.0
    for c in capas:
        p.append(_rect(110, y, 1070, y + c["mm"] * 1.6, c["color"] or "#ddd", "b n" if c["nuevo"] else "b"))
        y += c["mm"] * 1.6
    p.append(f'<text x="590" y="{y + 60:.0f}" class="tx" text-anchor="middle">INT</text>')
    if not any(c["nuevo"] for c in capas):
        p.append(f'<path d="M590 {y + 20:.0f}V20m-45 70l45 -70l45 70" class="f"/>')
    return f'<svg viewBox="0 0 1180 {max(y + 90, 420):.0f}" class="corte" role="img" aria-label="Corte de la cubierta">{"".join(p)}</svg>'


def _svg_ventana(op: dict[str, Any]) -> str:
    lowe = not op["actual"]
    p = ['<rect x="470" y="40" width="240" height="70" fill="#EDEDED" class="b"/><rect x="470" y="700" width="240" height="70" fill="#EDEDED" class="b"/>',
         '<rect x="540" y="110" width="20" height="590" fill="#7CC4E8" class="b"/><rect x="620" y="110" width="20" height="590" fill="#7CC4E8" class="b"/>',
         '<text x="360" y="420" class="tx">EXT</text><text x="760" y="420" class="tx">INT</text>']
    if lowe:
        p.append('<path d="M618 110V700" stroke="#1E8E5A" stroke-width="10"/><text x="660" y="250" class="tn">Baja emisividad</text>')
    return f'<svg viewBox="0 0 1180 810" class="corte" role="img" aria-label="Esquema del termopanel">{"".join(p)}</svg>'


def _svg_mezcla(op: dict[str, Any], e_muro: float, e_losa: float) -> str:
    em, el = e_muro * 1000, e_losa * 1000
    color = HORMIGON if op["actual"] else "#9DB8A4"
    return (f'<svg viewBox="0 0 1180 950" class="corte" role="img" aria-label="Muro y losa de hormigón">'
            f'<path d="M330 0H{330 + em}V{520 - el}H{330 + em + 560}V520H{330 + em}V950H330Z" fill="{color}" class="b{"" if op["actual"] else " n"}"/></svg>')


def _corte(d: dict[str, Any], op: dict[str, Any], e_muro: float, e_losa: float) -> str:
    dib = d.get("dibujo")
    if dib == "muro_canto" and (op.get("termica") or {}).get("capas"):
        return _svg_muro(op, e_muro, e_losa)
    if dib == "capas" and (op.get("termica") or {}).get("capas"):
        return _svg_capas(op)
    if dib == "ventana":
        return _svg_ventana(op)
    if dib == "mezcla":
        return _svg_mezcla(op, e_muro, e_losa)
    return ""


# --------------------------------------------------------------------------- las tarjetas

def _cifras(d: dict[str, Any], op: dict[str, Any]) -> str:
    t, m, c, out = op.get("termica"), op.get("mejora") or {}, op.get("carbono"), []
    if t and t.get("u_pano") is not None:
        out.append(f'<dl class="u"><div><dt>Muro</dt><dd>{_n(t["u_pano"])}</dd></div><div><dt>Canto de losa</dt><dd>{_n(t["u_canto"])}</dd></div>'
                   f'<div><dt>Promedio</dt><dd>{_n(t["u_medio"])}</dd></div></dl><p class="uni">Transmitancia U, en W/m²K: mientras más baja, menos calor se pierde.</p>')
        if op["actual"] and t.get("perdida_por_canto_pct"):
            out.append(f'<p class="alerta">El canto de losa es el {_n(t["parte_canto_pct"], 1)} % de la fachada y el {t["perdida_por_canto_pct"]} % de su pérdida de calor.</p>')
    elif t and t.get("u_medio") is not None:
        out.append(f'<dl class="u"><div><dt>Transmitancia U{" del vidrio" if t.get("declarado") else ""}</dt><dd>{_n(t["u_medio"])}</dd></div></dl><p class="uni">En W/m²K: mientras más baja, menos calor se pierde.</p>')
    ve = texto_exigencia(d, op)
    if ve:
        out.append(f'<p class="norma {ve[1]}">{_e(ve[0])}</p>')
    if c:
        out.append(f'<p class="dato"><b>{_n(c["kg_por_unidad"], 0)}</b> kg CO₂e por {_e(c["unidad"])}' + (f' · {_n(c["total_t"], 0)} t en la partida' if "total_t" in c else "") + "</p>")
    if m.get("perdida_envolvente_pct"):
        out.append(f'<p class="mejora"><b>{m["perdida_envolvente_pct"]} %</b> menos pérdida de calor por este elemento</p>')
    if m.get("carbono_pct"):
        out.append(f'<p class="mejora"><b>{m["carbono_pct"]} %</b> menos carbono incorporado' + (f' ({_n(m["carbono_t"], 0)} t CO₂e)' if m.get("carbono_t") else "") + "</p>")
    return "".join(out)


def _tarjeta(d: dict[str, Any], op: dict[str, Any], e_muro: float, e_losa: float) -> str:
    actual = op["actual"]
    capas = "".join(f'<li{" class=n" if c["nuevo"] else ""}><i style="background:{_e(c["color"] or "#ddd")}"></i>{_e(c["nombre"])} · {_n(c["mm"], 0)} mm{" · nuevo o más grueso" if c["nuevo"] else ""}</li>'
                    for c in (op.get("termica") or {}).get("capas") or [])
    partes = [f'<p class="cab">{"Actual · lo que trae el proyecto" if actual else _e(op["letra"]) + " · " + _e(op.get("titulo") or "")}</p>',
              f'<h3>{_e(op["nombre"])}</h3>', _corte(d, op, e_muro, e_losa),
              f'<ul class="capas">{capas}</ul>' if capas else "", f'<p class="desc">{_e(op["descripcion"])}</p>', _cifras(d, op)]
    if actual and d.get("en_el_proyecto"):
        partes.append(f'<p class="cita">{_e(d["en_el_proyecto"])}</p>')
    if not actual:
        co = op["costo"]
        costo = (f'{_n(co["uf_por_unidad"])} UF/{_e(co["unidad"])} · {_n(co["total_uf"], 0)} UF en este proyecto' if co.get("total_uf") is not None
                 else f'{_e(co.get("orden_txt") or "sin estimar")} <span class="nota">(criterio del equipo, no un precio)</span>')
        if co.get("referencia"):
            costo += f'<br><span class="nota">{_e(co["referencia"]["texto"])}</span>'
        partes.append(f'<dl class="gc"><div class="g"><dt>Gana</dt><dd>{_e(op["gana"])}</dd></div><div class="c"><dt>Cuesta</dt><dd>{_e(op["cuesta"])}</dd></div>'
                      f'<div><dt>Costo</dt><dd>{costo}</dd></div></dl>')
        arr = op.get("arrastra") or {}
        if any(arr.values()):
            grupos = "".join(f"<h4>{_e(t)}</h4><ul>{''.join(f'<li>{_e(x)}</li>' for x in arr.get(k, []))}</ul>"
                             for k, t in (("especialidades", "Especialidades"), ("partidas", "Presupuesto"), ("obra", "Obra")) if arr.get(k))
            partes.append(f'<details class="arr"><summary>Qué arrastra hacia el resto del proyecto</summary>{grupos}</details>')
    fuentes = "".join(f'<li><a href="{_e(f["url"])}" target="_blank" rel="noopener">{_e(f["titulo"])}</a>{" · " + _e(f["organismo"]) if f.get("organismo") else ""}</li>'
                      for f in op.get("fuentes", []))
    if fuentes:
        partes.append(f'<div class="fuentes"><h4>{"De dónde sale" if not actual else "Fuente"}</h4><ul>{fuentes}</ul></div>')
    if not actual:
        partes.append(f'<button type="button" class="elegir" data-detalle="{_e(d["id"])}" data-alt="{_e(op["id"])}" aria-pressed="false">Elegir esta</button>')
    optima = " ".join(f"opt-{e}" for e in op.get("optima_de", []))
    cintas = "".join(f'<span class="cinta {e}">Óptima · {_e(ENFOQUE_TXT[e])}</span>' for e in op.get("optima_de", []))
    return (f'<article class="op {"actual" if actual else "alt"} {optima}" data-detalle="{_e(d["id"])}" data-alt="{_e(op["id"])}" '
            f'data-nombre="{_e(op.get("letra") or "")} · {_e(op["nombre"])}">{cintas}{"".join(partes)}</article>')


def _detalle(d: dict[str, Any], e_muro: float, e_losa: float) -> str:
    pa, ex = d.get("partida"), d.get("exigencia")
    meta = []
    if pa:
        meta.append(f'Presupuesto {_e(pa["item"])}: {_e(pa["descripcion"])} · {_n(pa["cantidad"], 0)} {_e(pa["unidad"])} · {_n(pa["total_uf"], 0)} UF')
    if ex:
        que = f'U máximo {_n(ex["valor"])} W/m²K' if ex["tipo"] == "u_max" else f'R100 mínimo del aislante {ex["valor"]}'
        meta.append(f'Exigencia en zona térmica {_e(ex["zona"])}: {que}. {_e(ex.get("vigencia") or "")} {_e(ex.get("nota") or "")} '
                    f'(<a href="{_e(ex["fuente"]["url"])}" target="_blank" rel="noopener">{_e(ex["fuente"]["titulo"])}</a>)')
    desc = ""
    if d.get("descartadas"):
        n = len(d["descartadas"])
        desc = (f'<p class="descartadas">{n} alternativa{"s" if n > 1 else ""} no se muestra{"n" if n > 1 else ""}: '
                f'{", ".join(_e(x["nombre"]) for x in d["descartadas"])}. Sin fuente pública verificada, Cady no la propone.</p>')
    arrastra = {a["id"]: a.get("arrastra") or {} for a in d["alternativas"]}
    metodo = f'<p class="metodo">Cómo se calculó: {_e(d["metodo"])}</p>' if d.get("metodo") else ""
    return (f'<section class="detalle" id="{_e(d["id"])}" data-arrastra="{_e(json.dumps(arrastra, ensure_ascii=False))}" data-nombre="{_e(d["codigo"])} · {_e(d["nombre"])}">'
            f'<header><p class="cod">{_e(d["codigo"])}</p><div><h2>{_e(d["nombre"])}</h2><p class="pq">{_e(d["por_que"])}</p>'
            f'{"".join(f"<p class=meta>{m}</p>" for m in meta)}</div></header>'
            f'<div class="fila">{"".join(_tarjeta(d, op, e_muro, e_losa) for op in [d["actual"]] + d["alternativas"])}</div>'
            f'{metodo}{desc}</section>')


def generar_pagina(proyecto: Proyecto, *, base_api: str = "", volver: str | None = None) -> str:
    datos = detalles_de(proyecto)
    f = datos["proyecto"]
    e_muro = float(proyecto.parametros.get("e_ext", {}).get("valor", 0.2))
    e_losa = float(proyecto.parametros.get("e_losa", {}).get("valor", 0.15))
    base = base_api.rstrip("/")
    otros = "".join(f'<a class="pil{" fuerte" if i == proyecto.id else ""}" href="{_e(base)}/detalles?proyecto={_e(i)}"{" aria-current=page" if i == proyecto.id else ""}>{_e(cargar_proyecto(i).nombre)}</a>'
                    for i in listar_proyectos())
    comandos = "".join(f'<li><button type="button" class="cmd" data-cmd="{c}" title="Copiar">{c}</button><span>{_e(t)}</span></li>' for c, t in COMANDOS)
    cfg = {"proyecto": proyecto.id, "nombre": proyecto.nombre, "puente": "http://127.0.0.1:8765"}
    return (PLANTILLA.replace("@@FUENTES@@", FUENTES).replace("@@LOGO@@", LOGO).replace("@@CADY@@", CADY).replace("@@CSS@@", CSS)
            .replace("@@JS@@", JS).replace("@@CFG@@", json.dumps(cfg, ensure_ascii=False).replace("</", "<\\/"))
            .replace("@@TITULO@@", _e(proyecto.nombre)).replace("@@OTROS@@", otros).replace("@@COMANDOS@@", comandos)
            .replace("@@VOLVER@@", f'<a class="pil" href="{_e(volver)}">← Volver a la obra</a>' if volver else '<a class="pil" href="/">Tus obras</a>')
            .replace("@@FICHA@@", " · ".join(_e(x) for x in (f.get("comuna"), f.get("tipologia"), f.get("estructura")) if x))
            .replace("@@AVISO@@", _e(datos["aviso"])).replace("@@REGLA@@", _e(datos["regla"]))
            .replace("@@PATIO@@", f"{_e(base)}/match" + (f"?volver={_e(quote(volver, safe='/'))}" if volver else ""))
            .replace("@@VISOR@@", f"{_e(base)}/proyectos/{_e(proyecto.id)}/3d").replace("@@DXF@@", f"{_e(base)}/proyectos/{_e(proyecto.id)}/dxf3d?vista=2d")
            .replace("@@DETALLES@@", "".join(_detalle(d, e_muro, e_losa) for d in datos["detalles"])))


PLANTILLA = """<!DOCTYPE html>
<html lang="es-CL">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Cady · los detalles de @@TITULO@@ · Brickies by NextBrick</title>
<link rel="icon" href="data:,">
@@FUENTES@@
<style>@@CSS@@</style>
</head>
<body>
<div class="app">
<header class="cabeza">
  <a class="marca" href="/">@@LOGO@@<span class="nombre"><b>Brickies</b><small>by NextBrick</small></span></a>
  <nav class="enlaces">@@VOLVER@@<a class="pil" href="@@PATIO@@">Patio de pruebas: mover una vivienda en un lote</a><span id="puente" class="puente apagado">AutoCAD: buscando…</span></nav>
</header>
<div class="cab-txt">@@CADY@@<div>
  <p class="kicker"><b>Cady</b> · el detalle constructivo</p>
  <h1>Un detalle, sus alternativas</h1>
  <p class="bajada">@@REGLA@@</p>
</div></div>
<nav class="proyectos" aria-label="Proyecto">@@OTROS@@</nav>
<section class="proyecto">
  <div>
    <h2>@@TITULO@@</h2>
    <p class="ficha">@@FICHA@@</p>
    <p class="aviso">@@AVISO@@</p>
  </div>
  <div class="cad">
    <div class="acc"><button type="button" class="pil fuerte negro" id="abrir">Abrir en AutoCAD</button>
      <button type="button" class="pil" id="reiniciar" hidden>Reiniciar AutoCAD</button>
      <a class="pil" href="@@VISOR@@" target="_blank" rel="noopener">Ver en 3D aquí</a><a class="pil" href="@@DXF@@" download>Descargar DXF</a></div>
    <p id="estado" class="estado" role="status">Se abre en planta (2D), con la hoja de detalles a la derecha. Después, en AutoCAD:</p>
    <ol class="cmds">@@COMANDOS@@</ol>
  </div>
</section>
<div class="enfoque" role="group" aria-label="Marcar la óptima">
  <span>Marcar la mejor de cada detalle:</span>
  <button type="button" data-enfoque="ecologica" aria-pressed="true">Más ecológica</button>
  <button type="button" data-enfoque="economica" aria-pressed="false">Más económica</button>
  <button type="button" data-enfoque="" aria-pressed="false">Ninguna</button>
</div>
<main id="detalles" class="e-ecologica">@@DETALLES@@</main>
<section class="eleccion" id="eleccion" hidden>
  <h2>Lo que eligió quien firma el proyecto</h2>
  <p class="suave">Queda guardado en este navegador. Cady lista qué cambia aguas abajo; no cambia el proyecto por su cuenta.</p>
  <div id="elegidas"></div>
  <button type="button" class="pil" id="borrar">Borrar la elección</button>
</section>
</div>
<script>window.CADY = @@CFG@@;</script>
<script>@@JS@@</script>
</body>
</html>
"""

CSS = """
:root{--tinta:#101014;--suave:#4b4b55;--tenue:#6B6B73;--bg:#F6F6F4;--blanco:#fff;--linea:rgba(16,16,20,.12);--borde:#D6D6D0;--caja:#FAFAF8;
--ac:#C8102E;--af:#F8D7DC;--verde:#1E8E5A;--vf:#E3F3EA;--azul:#2F6BFF;--zf:#E4ECFF;--amarillo:#E0A000;--gris:#A3A3AB;--rojo:#B3261E;
--titulo:'JetBrains Mono',ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;--texto:'Instrument Sans',system-ui,-apple-system,'Segoe UI',Roboto,Arial,sans-serif;color-scheme:light}
*{box-sizing:border-box}html{font-size:16px}
body{margin:0;background:var(--bg);color:var(--tinta);font-family:var(--texto);font-size:15px;line-height:1.45;-webkit-font-smoothing:antialiased}
button{font:inherit;color:inherit;cursor:pointer}a{color:inherit;text-underline-offset:2px}
:focus-visible{outline:3px solid var(--tinta);outline-offset:2px}.suave{color:var(--suave)}[hidden]{display:none!important}
.app{max-width:1680px;margin:0 auto;padding:0 28px 80px}
.cabeza{display:flex;align-items:center;justify-content:space-between;gap:12px 20px;flex-wrap:wrap;padding:18px 0}
.marca{display:inline-flex;align-items:center;text-decoration:none}.marca .logo{width:40px;height:40px;margin-right:10px}
.marca b{font-family:var(--titulo);font-weight:800;font-size:24px;letter-spacing:-.04em}.marca small{margin-left:4px;font-size:10.5px;color:var(--suave)}
.enlaces{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.pil{display:inline-flex;align-items:center;height:36px;padding:0 15px;border:1.5px solid var(--borde);border-radius:999px;background:var(--blanco);font-size:14px;font-weight:600;text-decoration:none;white-space:nowrap}
.pil:hover:not(:disabled){border-color:var(--tinta)}.pil.fuerte{border:2px solid var(--tinta)}.pil.negro{background:var(--tinta);color:#fff;height:44px;padding:0 22px;font-size:15px}
.pil:disabled{opacity:.55;cursor:default}
.puente{display:inline-flex;align-items:center;gap:8px;height:36px;padding:0 14px;border-radius:999px;font-size:13.5px;color:var(--suave);border:1.5px dashed var(--borde);white-space:nowrap}
.puente::before{content:"";width:9px;height:9px;border-radius:50%;background:var(--gris)}
.puente.listo{border-style:solid;background:var(--blanco);color:var(--tinta)}.puente.listo::before{background:var(--verde)}
.puente.espera{border-style:solid;background:var(--blanco)}.puente.espera::before{background:var(--amarillo)}
.puente.conectar{border:1.5px solid var(--tinta);background:var(--blanco);color:var(--tinta);font-weight:600;cursor:pointer}.puente.conectar::before{background:var(--tinta)}
.cab-txt{display:flex;align-items:flex-end;gap:18px;padding:6px 0 18px}.cady{flex:none;width:76px;height:76px}
.kicker{margin:0;font-size:13.5px;color:var(--suave)}.kicker b{color:var(--ac)}
h1{margin:2px 0 6px;font-family:var(--titulo);font-weight:800;font-size:clamp(26px,3vw,38px);line-height:1.08;letter-spacing:-.03em}
.bajada{margin:0;max-width:90ch;color:var(--suave)}
.proyectos{display:flex;gap:8px;flex-wrap:wrap;margin:4px 0 14px}
.proyecto{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.15fr);gap:24px;padding:20px 22px;background:var(--blanco);border:1px solid var(--linea);border-radius:18px}
.proyecto h2{margin:0;font-family:var(--titulo);font-weight:800;font-size:24px;letter-spacing:-.03em}
.ficha{margin:4px 0 8px;color:var(--suave)}.aviso{margin:0;font-size:13px;color:var(--tenue);max-width:70ch}
.acc{display:flex;gap:8px;flex-wrap:wrap;align-items:center}.estado{margin:12px 0 6px;font-size:14px;color:var(--suave);min-height:1.45em}
.estado.ok{color:var(--verde);font-weight:600}.estado.mal{color:var(--rojo);font-weight:600}
.cmds{margin:0;padding:0;list-style:none;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px 18px;counter-reset:c}
.cmds li{display:flex;align-items:center;gap:8px;font-size:13.5px;color:var(--suave);counter-increment:c}.cmds li::before{content:counter(c);font-family:var(--titulo);font-weight:800;color:var(--tenue);width:1ch}
.cmd{font-family:var(--titulo);font-weight:700;font-size:13px;background:var(--tinta);color:#C9F26B;border:0;border-radius:7px;padding:4px 9px}
.cmd.copiado{background:var(--verde);color:#fff}
.enfoque{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:22px 0 6px;font-size:14px;color:var(--suave)}
.enfoque button{height:34px;padding:0 14px;border-radius:999px;border:1.5px solid var(--borde);background:var(--blanco);font-weight:600;font-size:13.5px;color:var(--tinta)}
.enfoque button[aria-pressed=true]{background:var(--tinta);color:#fff;border-color:var(--tinta)}
.detalle{margin-top:26px;padding-top:22px;border-top:1px solid var(--linea)}
.detalle>header{display:flex;gap:16px;align-items:flex-start;margin-bottom:14px}
.cod{margin:0;font-family:var(--titulo);font-weight:800;font-size:30px;color:var(--ac);letter-spacing:-.04em}
.detalle h2{margin:0;font-family:var(--titulo);font-weight:800;font-size:22px;letter-spacing:-.03em}
.pq{margin:2px 0 4px;color:var(--suave);max-width:90ch}.meta{margin:0;font-size:13px;color:var(--tenue)}
.fila{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:14px;align-items:stretch}
.op{position:relative;display:flex;flex-direction:column;gap:8px;padding:16px 16px 14px;background:var(--blanco);border:1.5px solid var(--linea);border-radius:16px;min-width:0}
.op.actual{background:var(--caja);border-style:dashed;border-color:var(--borde)}
.op .cab{margin:0;font-size:12px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--tenue)}.op.actual .cab{color:var(--ac)}
.op h3{margin:0;font-family:var(--titulo);font-weight:800;font-size:17px;line-height:1.2;letter-spacing:-.02em}
.corte{width:100%;height:190px;background:#1E2227;border-radius:10px}
.corte .b{stroke:#11141a;stroke-width:5}.corte .n{stroke:#3DDC84;stroke-width:9}.corte .f{fill:none;stroke:#FF5A4D;stroke-width:13;stroke-linecap:round;stroke-linejoin:round}
.corte text{font-family:var(--texto);font-size:50px;fill:#C8CDD4}.corte .tf{fill:#FF7A6E;font-weight:600}.corte .tn{fill:#3DDC84;font-weight:600}
.capas{margin:0;padding:0;list-style:none;font-size:12.5px;color:var(--suave)}.capas li{display:flex;align-items:center;gap:7px}.capas i{width:14px;height:10px;border-radius:2px;border:1px solid rgba(0,0,0,.25)}
.capas .n{color:var(--verde);font-weight:600}
.desc{margin:0;font-size:14px}.cita{margin:0;font-size:12.5px;color:var(--tenue);font-style:italic}
.u{display:flex;gap:14px;margin:2px 0 0}.u div{min-width:0}.u dt{font-size:11.5px;color:var(--tenue)}.u dd{margin:0;font-family:var(--titulo);font-weight:800;font-size:22px;letter-spacing:-.03em}
.uni{margin:0;font-size:11.5px;color:var(--tenue)}.alerta{margin:0;font-size:13.5px;font-weight:600;color:var(--rojo)}
.norma{margin:0;padding:6px 10px;border-radius:9px;font-size:13.5px;font-weight:600}.norma.ok{background:var(--vf);color:#0E5A37}
.norma.mal{background:#FBE4E1;color:var(--rojo)}.norma.duda{background:#FFF3D1;color:#6B4E00}
.mejora{margin:0;padding:7px 10px;border-radius:9px;background:var(--vf);color:#0E5A37;font-size:13.5px}.mejora b{font-family:var(--titulo);font-size:17px}
.dato{margin:0;font-size:13.5px}.dato b{font-family:var(--titulo);font-size:17px}
.gc{margin:2px 0 0;display:grid;gap:5px}.gc div{display:grid;grid-template-columns:4.6em 1fr;gap:8px;font-size:13.5px}.gc dt{font-weight:700;color:var(--tenue)}.gc dd{margin:0}
.gc .g dt{color:var(--verde)}.gc .c dt{color:var(--ac)}.nota{color:var(--tenue);font-size:12px}
.arr{font-size:13px}.arr summary{cursor:pointer;font-weight:600}.arr h4,.fuentes h4{margin:8px 0 2px;font-size:11.5px;letter-spacing:.04em;text-transform:uppercase;color:var(--tenue)}
.arr ul,.fuentes ul{margin:0;padding-left:1.1em}.fuentes{font-size:12.5px;color:var(--suave);margin-top:auto}
.elegir{align-self:flex-start;height:36px;padding:0 16px;border-radius:999px;border:2px solid var(--tinta);background:var(--blanco);font-weight:700;font-size:14px}
.elegir[aria-pressed=true]{background:var(--tinta);color:#fff}
.cinta{display:none;position:absolute;top:-11px;right:14px;padding:2px 10px;border-radius:999px;font-size:11.5px;font-weight:700;color:#fff}
.cinta.ecologica{background:var(--verde)}.cinta.economica{background:var(--azul)}
.e-ecologica .opt-ecologica{border-color:var(--verde);box-shadow:0 0 0 3px var(--vf)}.e-ecologica .opt-ecologica .cinta.ecologica{display:block}
.e-economica .opt-economica{border-color:var(--azul);box-shadow:0 0 0 3px var(--zf)}.e-economica .opt-economica .cinta.economica{display:block}
.op.elegida{border-color:var(--tinta);box-shadow:0 0 0 3px rgba(16,16,20,.14)}
.metodo,.descartadas{margin:10px 0 0;font-size:12.5px;color:var(--tenue);max-width:110ch}
.eleccion{margin-top:34px;padding:20px 22px;background:var(--blanco);border:2px solid var(--tinta);border-radius:18px}
.eleccion h2{margin:0 0 2px;font-family:var(--titulo);font-weight:800;font-size:20px}
.elegida-fila{padding:12px 0;border-top:1px solid var(--linea)}.elegida-fila h3{margin:0 0 4px;font-size:15px}
.elegida-fila .cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:6px 20px;font-size:13.5px}
.elegida-fila h4{margin:0 0 2px;font-size:11.5px;letter-spacing:.04em;text-transform:uppercase;color:var(--tenue)}.elegida-fila ul{margin:0;padding-left:1.1em}
@media (max-width:900px){.proyecto{grid-template-columns:1fr}.cmds{grid-template-columns:1fr}.app{padding:0 16px 60px}}
"""

JS = r"""
(function () {
  'use strict';
  const C = window.CADY, $ = s => document.querySelector(s), $$ = s => Array.from(document.querySelectorAll(s));
  const LLAVE = 'cady-detalles:' + C.proyecto;
  // ---------- marcar la óptima
  $$('.enfoque button').forEach(b => b.addEventListener('click', () => {
    $$('.enfoque button').forEach(x => x.setAttribute('aria-pressed', String(x === b)));
    $('#detalles').className = b.dataset.enfoque ? 'e-' + b.dataset.enfoque : '';
  }));
  // ---------- la elección de quien firma
  const leer = () => { try { return JSON.parse(localStorage.getItem(LLAVE)) || {}; } catch (e) { return {}; } };
  const esc = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  function pintar() {
    const el = leer(), filas = [];
    $$('.op.alt').forEach(a => {
      const si = el[a.dataset.detalle] === a.dataset.alt;
      a.classList.toggle('elegida', si);
      const b = a.querySelector('.elegir');
      b.setAttribute('aria-pressed', String(si)); b.textContent = si ? 'Elegida' : 'Elegir esta';
    });
    $$('.detalle').forEach(d => {
      const alt = el[d.id]; if (!alt) return;
      const arr = (JSON.parse(d.dataset.arrastra) || {})[alt] || {}, t = d.querySelector('.op.alt[data-alt="' + alt + '"]');
      if (!t) return;
      const cols = [['especialidades', 'Especialidades'], ['partidas', 'Presupuesto'], ['obra', 'Obra']].filter(k => (arr[k[0]] || []).length)
        .map(k => '<div><h4>' + k[1] + '</h4><ul>' + arr[k[0]].map(x => '<li>' + esc(x) + '</li>').join('') + '</ul></div>').join('');
      filas.push('<div class="elegida-fila"><h3>' + esc(d.dataset.nombre) + ': ' + esc(t.dataset.nombre) + '</h3><div class="cols">' + cols + '</div></div>');
    });
    $('#elegidas').innerHTML = filas.join('');
    $('#eleccion').hidden = !filas.length;
  }
  $$('.elegir').forEach(b => b.addEventListener('click', () => {
    const el = leer();
    if (el[b.dataset.detalle] === b.dataset.alt) delete el[b.dataset.detalle]; else el[b.dataset.detalle] = b.dataset.alt;
    try { localStorage.setItem(LLAVE, JSON.stringify(el)); } catch (e) { /* sin almacenamiento: no se guarda */ }
    pintar();
  }));
  $('#borrar').addEventListener('click', () => { try { localStorage.removeItem(LLAVE); } catch (e) { /* nada */ } pintar(); });
  pintar();
  // ---------- copiar un comando
  $$('.cmd').forEach(b => b.addEventListener('click', async () => {
    try { await navigator.clipboard.writeText(b.dataset.cmd); b.classList.add('copiado'); setTimeout(() => b.classList.remove('copiado'), 900); } catch (e) { /* sin permiso: se escribe a mano */ }
  }));
  // ---------- el puente de AutoCAD (en este computador)
  const q = new URLSearchParams(location.search).get('puente');
  const BASE = q && /^http:\/\/(127\.0\.0\.1|localhost)(:\d{2,5})?$/.test(q) ? q : C.puente;
  async function pedir(ruta, cuerpo, ms) {
    const ctl = new AbortController(), t = setTimeout(() => ctl.abort(), ms || 4000);
    try {
      const r = await fetch(BASE + ruta, {cache: 'no-store', signal: ctl.signal, method: cuerpo ? 'POST' : 'GET',
        headers: cuerpo ? {'Content-Type': 'application/json'} : undefined, body: cuerpo ? JSON.stringify(cuerpo) : undefined});
      let j = null; try { j = await r.json(); } catch (e) { j = null; }
      if (!r.ok) { const er = new Error((j && j.error) || 'El puente respondió ' + r.status); er.status = r.status; throw er; }
      return j;
    } finally { clearTimeout(t); }
  }
  const REMOTA = location.protocol === 'https:' && !/^(127\.0\.0\.1|localhost|\[::1\])$/.test(location.hostname);
  async function permiso() {
    if (!REMOTA || !navigator.permissions || !navigator.permissions.query) return null;
    for (const name of ['loopback-network', 'local-network-access', 'local-network']) {
      try { return (await navigator.permissions.query({name})).state; } catch (e) { /* nombre que este navegador no conoce */ }
    }
    return null;
  }
  const A = {on: false, sabe: false, hablo: false, reloj: null};
  const pil = $('#puente'), estado = $('#estado');
  function pildora(clase, texto, titulo, boton) {
    pil.className = 'puente ' + clase; pil.textContent = texto; pil.title = titulo || '';
    if (boton) { pil.setAttribute('role', 'button'); pil.tabIndex = 0; } else { pil.removeAttribute('role'); pil.removeAttribute('tabindex'); }
  }
  function decir(txt, clase) { estado.textContent = txt; estado.className = 'estado' + (clase ? ' ' + clase : ''); }
  async function revisar(pedido) {
    clearTimeout(A.reloj);
    const p = A.hablo ? null : await permiso(), pregunta = p === 'prompt' || p === 'denied';
    if (pregunta && !pedido) {
      pildora('conectar', 'Conectar con AutoCAD', 'Si tienes AutoCAD en este computador, haz clic: tu navegador te va a preguntar si esta página puede conectarse con él.', true);
      return false;
    }
    if (pregunta) pildora('espera', 'Acepta el aviso de tu navegador…', 'Tu navegador pregunta si esta página puede conectarse con este computador. Dile que sí.');
    let e = null;
    try { e = await pedir('/autocad/estado', null, pregunta ? 90000 : 3000); } catch (err) { e = null; }
    A.on = !!(e && e.ok); if (A.on) A.hablo = true;
    A.sabe = !!(e && Array.isArray(e.proyectos) && e.proyectos.some(x => x.id === C.proyecto));
    $('#reiniciar').hidden = !A.on;
    if (!A.on) {
      pildora(pregunta ? 'conectar' : 'apagado', pregunta ? 'AutoCAD: no se conectó · reintentar' : 'AutoCAD: puente apagado',
        'El puente local (' + BASE + ') no respondió. Enciéndelo en este computador: uv run python autocad/puente.py --teclas', pregunta);
    } else if (!A.sabe) {
      pildora('espera', 'Puente encendido · versión anterior', 'Este puente todavía no sabe abrir proyectos: git pull y vuelve a encenderlo.');
    } else {
      pildora('listo', e.autocad_cargado ? 'AutoCAD conectado' : 'Puente encendido', 'Puente local ' + BASE + (e.modo ? ' · modo ' + e.modo : ''));
    }
    A.reloj = setTimeout(() => revisar(), A.on ? 5000 : 20000);
    return A.on;
  }
  pil.addEventListener('click', () => { if (pil.getAttribute('role') === 'button') revisar(true); });
  pil.addEventListener('keydown', ev => { if ((ev.key === 'Enter' || ev.key === ' ') && pil.getAttribute('role') === 'button') { ev.preventDefault(); revisar(true); } });
  async function seguir(id, intento) {
    let r = null;
    try { r = await pedir('/autocad/pendiente/' + encodeURIComponent(id)); } catch (e) { r = null; }
    if (r && r.paso === 'error') { decir(r.paso_txt || 'AutoCAD no lo abrió.', 'mal'); $('#abrir').disabled = false; return; }
    if (r && (r.paso === 'listo' || r.paso === 'dibujado' || r.estado === 'listo')) { decir(r.paso_txt || 'Abierto en planta (2D). Ahora, en AutoCAD:', 'ok'); $('#abrir').disabled = false; return; }
    if (r && r.paso_txt) decir(r.paso_txt);
    if (intento > 90) { decir('AutoCAD está tardando. Mira su ventana: el proyecto debería estar abierto en planta.', ''); $('#abrir').disabled = false; return; }
    setTimeout(() => seguir(id, intento + 1), 1000);
  }
  $('#abrir').addEventListener('click', async () => {
    const b = $('#abrir'); b.disabled = true;
    decir('Buscando AutoCAD en este computador…');
    if (!(await revisar(true))) {
      decir('No encontré el puente de AutoCAD en este computador. Enciéndelo, o descarga el DXF y ábrelo a mano: trae la planta, el 3D y la hoja de detalles.', 'mal');
      b.disabled = false; return;
    }
    if (!A.sabe) { decir('El puente de este computador es de una versión anterior y no sabe abrir proyectos: actualízalo (git pull) y vuelve a encenderlo.', 'mal'); b.disabled = false; return; }
    try {
      const r = await pedir('/autocad/abrir', {proyecto: C.proyecto, vista: '2d'}, 30000);
      if (r.accion === 'error_al_abrir') { decir(r.instruccion || 'No se pudo abrir AutoCAD.', 'mal'); b.disabled = false; return; }
      decir(r.paso_txt || r.instruccion || 'Abriendo ' + C.nombre + ' en AutoCAD…');
      if (r.un_clic && r.pendiente_id) seguir(r.pendiente_id, 0);
      else { decir(r.que_hacer || 'Abierto en planta (2D). Ahora, en AutoCAD:', 'ok'); b.disabled = false; }
    } catch (e) { decir(e.status ? e.message : 'AutoCAD no responde: revisa que el puente siga encendido.', 'mal'); b.disabled = false; }
  });
  $('#reiniciar').addEventListener('click', async () => {
    try { await pedir('/autocad/reiniciar', {}); decir('AutoCAD quedó libre: descarté lo que estaba esperando.', 'ok'); }
    catch (e) { decir(e.status ? e.message : 'AutoCAD no responde: revisa que el puente siga encendido.', 'mal'); }
  });
  revisar();
})();
"""
