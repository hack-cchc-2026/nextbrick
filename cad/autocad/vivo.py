"""Lo que se dibuja en vivo en AutoCAD: exactamente la lámina del DXF del motor.

`nextbrick_cad.dxf.exportar_dxf(…, en_vivo=True)` arma una lámina de emplazamiento: la planta a escala
de lámina (el dibujo es 1:1 en metros; los textos, trazos y achurados se miden en mm de papel por
la escala elegida), los cortes A-A y B-B, y el cuadro de rótulos con el veredicto grande y solo lo
que falla o queda pendiente. Aquí cada entidad de ese documento se traduce a `entmake` (ver
entmake.py), sin quitar ni agregar nada: lo que se ve en AutoCAD es lo que baja la web.

El detalle completo (cada chequeo con su frase y su fuente) va en la capa NB-DETALLE, apagada, y
además en renglones `nb:detalle` que el comando NBDETALLE imprime en la línea de comandos.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from ezdxf import bbox
from ezdxf.document import Drawing
from nextbrick_cad.dxf import (APPID, CAPA_DETALLE, CAPAS, CAPAS_APAGADAS, caja_lamina, exportar_dxf,
                               lineas_detalle)
from nextbrick_cad.escena import VEREDICTO_TXT, construir
from nextbrick_cad.motor import Evaluacion

import entmake as E

CAPA_HUELLA, CAPA_NOTA = "NB-HUELLA", "NB-NOTA"
ETIQUETA_VIVIENDA = "vivienda"  # lo que nextbrick.lsp agrupa para moverlo de una vez
REGIMEN_CORTO = {"general": "general", "art_6_2_9": "art. 6.2.9"}
MARGEN_ZONA = 0.03  # margen del encuadre, relativo al lado mayor de la lámina


@dataclass
class Dibujo:
    programa: str
    info: dict[str, Any]
    entidades: int
    lineas: list[str] = field(default_factory=list)
    detalle: list[str] = field(default_factory=list)


def caja(entidades: list[Any]) -> tuple[float, float, float, float]:
    b = bbox.extents(entidades, fast=True)
    if not b.has_data:
        return (0.0, 0.0, 10.0, 10.0)
    return (b.extmin.x, b.extmin.y, b.extmax.x, b.extmax.y)


def _con_margen(z: tuple[float, float, float, float]) -> list[float]:
    x0, y0, x1, y1 = z
    m = MARGEN_ZONA * max(x1 - x0, y1 - y0)
    return [round(x0 - m, 3), round(y0 - m, 3), round(x1 + m, 3), round(y1 + m, 3)]


def _union(a: tuple[float, ...] | list[float], b: tuple[float, ...] | list[float]) -> tuple[float, float, float, float]:
    return (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))


# Un adorno opcional (la franja de NBDEMO): recibe el documento de la lámina y lo que ocupa la lámina, agrega
# sus entidades (en capas propias) y devuelve lo que ocupan ellas, para encuadrarlas también.
Decorar = Callable[[Drawing, tuple[float, float, float, float]], tuple[float, float, float, float] | None]


def lineas_veredicto(ev: Evaluacion, otro: Evaluacion | None = None, avisos: list[str] | None = None) -> list[str]:
    """Lo que se imprime en la línea de comandos: el veredicto en una línea y lo que falla debajo."""
    v = ev.verificacion
    malos = [c for c in v.chequeos if c.estado == "no_cumple"]
    txt = VEREDICTO_TXT.get(ev.veredicto, ev.veredicto).upper()
    primera = f"NextBrick [{REGIMEN_CORTO.get(ev.regimen, ev.regimen)}] {v.lote.nombre or v.lote.id}: {txt}"
    if malos:
        primera += " · falla: " + ", ".join(c.titulo.split(" (")[0].lower() for c in malos)
    out = [primera]
    for c in malos:
        out.append(f"  [no cumple] {c.titulo}: {c.frase}")
    dudas = [c for c in [*v.chequeos, *v.condiciones] if c.estado == "por_confirmar"]
    if dudas:
        out.append(f"  {len(dudas)} punto(s) por confirmar con la Dirección de Obras (NBDETALLE).")
    if otro is not None:
        out.append(f"  Con {REGIMEN_CORTO.get(otro.regimen, otro.regimen)}: "
                   f"{VEREDICTO_TXT.get(otro.veredicto, otro.veredicto).lower()} (NBREGIMEN para cambiar).")
    for a in avisos or []:
        out.append(f"  aviso: {a}")
    buenos = sum(1 for c in v.chequeos if c.estado == "cumple")
    out.append(f"  {buenos} chequeos cumplen · el detalle con sus fuentes: NBDETALLE")
    return out


def dibujo_vivo(ev: Evaluacion, *, id_: str, accion: str, otro: Evaluacion | None = None,
                avisos: list[str] | None = None, extra: dict[str, Any] | None = None,
                decorar: Decorar | None = None, capas_extra: dict[str, tuple[int, int, str]] | None = None,
                encuadrar: bool = True) -> Dibujo:
    """Programa AutoLISP que dibuja `ev` (un régimen) en el dibujo abierto.

    `decorar` (opcional) agrega entidades propias al documento antes de traducirlo (la franja de NBDEMO, en
    sus capas `capas_extra`); el encuadre las incluye, pero la zona que se guarda en el dibujo es la de la
    lámina sola. Con `encuadrar=False` (NBMUEVE, si la casa sigue a la vista) AutoCAD no cambia el zoom."""
    esc = construir(ev)
    doc = exportar_dxf(ev, otro=otro, en_vivo=True)
    msp = doc.modelspace()

    # lo que ocupará la lámina, con un margen: AutoCAD encuadra esto ANTES de dibujar, para que después
    # no haya más comandos y un solo U deshaga el comando NextBrick entero
    lamina = caja_lamina(doc)
    zona = _con_margen(lamina)
    detalle_mt = [e for e in msp if e.dxf.layer.upper() == CAPA_DETALLE]
    zd = lamina
    if detalle_mt:
        b = bbox.extents(detalle_mt)  # el MTEXT medido de verdad (con su texto envuelto)
        if b.has_data:
            zd = (min(zd[0], b.extmin.x), min(zd[1], b.extmin.y), max(zd[2], b.extmax.x), max(zd[3], b.extmax.y))
    zona_detalle = _con_margen(zd)
    encuadre, encuadre_detalle = zona, zona_detalle
    capas = CAPAS
    if decorar is not None:
        adorno = decorar(doc, lamina)
        capas = {**CAPAS, **(capas_extra or {})}
        if adorno is not None:
            encuadre = _con_margen(_union(lamina, adorno))
            encuadre_detalle = _con_margen(_union(zd, adorno))
    entidades = list(msp)

    prog = E.Programa(id_, f"{accion} · {ev.verificacion.vit.id} en {ev.verificacion.lote.id} · {ev.regimen}")
    prog.inicio(encuadre if encuadrar else None)
    E.tablas_de(doc, prog, capas, apagadas=CAPAS_APAGADAS)
    for e in entidades:
        etiqueta = ETIQUETA_VIVIENDA if e.dxf.layer.upper() == CAPA_HUELLA else None
        alt = E.alternativa_cota(e) if e.dxftype() == "DIMENSION" else None
        prog.entidad(E.pares_entidad(e, xdata_de=(APPID,)), etiqueta, alt)  # la huella lleva la marca de orden
    detalle = [t for t, _ in lineas_detalle(esc, otro, ev)]
    for t in detalle:
        prog.detalle(t)

    v = ev.verificacion
    lineas = lineas_veredicto(ev, otro, avisos)
    info: dict[str, Any] = {
        "id": id_, "accion": accion, "vit": v.vit.id, "lote": v.lote.id, "regimen": ev.regimen,
        "frente": int(v.lote.frente_arista), "nv": len(v.vit.huella), "veredicto": ev.veredicto,
        "veredicto_txt": VEREDICTO_TXT.get(ev.veredicto, ev.veredicto),
        "otro_regimen": otro.regimen if otro is not None else None,
        "otro_veredicto": otro.veredicto if otro is not None else None,
        "escala": int(doc.header.custom_vars.get("NB_ESCALA") or 0) if doc.header.custom_vars.has_tag("NB_ESCALA") else None,
        "zona": zona, "zona_detalle": zona_detalle, "entidades": prog.entidades,
        "lineas": lineas,
    }
    if decorar is not None:
        info.update(encuadre=encuadre, encuadre_detalle=encuadre_detalle)
    if extra:
        info.update(extra)
    prog.fin(info)
    return Dibujo(prog.texto(), info, prog.entidades, lineas, detalle)
