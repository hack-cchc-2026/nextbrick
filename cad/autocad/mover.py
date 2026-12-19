"""NBMUEVE: mover la casa dibujada en los términos del lote y verificarla en cada paso (lo que contesta el puente).

nextbrick.lsp manda la acción `mover` con lo mismo que NBVERIFICA (el lote y la casa tal como están dibujados) y
un movimiento:

    {"direccion": "izquierda" | "derecha" | "fondo" | "calle", "metros": 1}   un paso, en los términos del lote
    {"girar": 90}                                                              grados, antihorario, en torno al centro
    {"dx": 1.5, "dy": -2}                                                      metros en X e Y del dibujo (un clic)
    {"mejor": true}                                                            como NBMEJOR

Las direcciones salen de la arista de frente del lote dibujado (el número de arista que guardó el puente; en un
lote de esquina, el frente principal), no de los ejes X e Y del dibujo: parado en la calle y mirando el lote,
«izquierda» es su izquierda y «fondo» es alejarse de la calle. El puente mueve la casa, la verifica igual que
NBVERIFICA (`Puente.evaluar_dibujado`) y redibuja la lámina. La línea de comandos recibe UNA línea:

    NO CABE · distancia a los vecinos: a 2,21 m; mín. 4 m; también rasantes · quedó a 4 m a la izquierda de la mejor posición
    CABE · a 6,21 m del vecino más cercano (mín. 4 m)

Si la casa sigue a la vista después de moverla, el dibujo no se encuadra de nuevo (se respeta el zoom del usuario).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from nextbrick_cad.formato import m as fm
from nextbrick_cad.formato import num_es
from nextbrick_cad.geometria import norm_angulo
from nextbrick_cad.motor import Evaluacion
from shapely import affinity
from shapely.geometry import Polygon

import demo as D
import entmake as E
import vivo as V

if TYPE_CHECKING:
    from puente import Puente, Respuesta

DIRECCIONES = ("izquierda", "derecha", "fondo", "calle")
MAX_METROS = 500.0  # un paso o un desplazamiento más largo que esto no es un ajuste: es un error de tipeo
CABEN = ("cabe", "cabe_con_complementos", "cabe_sujeto_a_confirmacion")
MARGEN_VISTA = 0.02  # la casa tiene que quedar a la vista con este margen (relativo al lado mayor de la vista)


# --------------------------------------------------------------------------- geometría del lote


@dataclass(frozen=True)
class Ejes:
    """Hacia dónde queda cada dirección en el dibujo (vectores unitarios), según la arista de frente del lote."""

    fondo: tuple[float, float]  # alejarse de la calle (hacia adentro del lote)
    izquierda: tuple[float, float]  # la izquierda de quien está en la calle mirando el lote

    def vector(self, direccion: str, metros: float) -> tuple[float, float]:
        f, i = self.fondo, self.izquierda
        ux, uy = {"fondo": f, "calle": (-f[0], -f[1]), "izquierda": i, "derecha": (-i[0], -i[1])}[direccion]
        return (ux * metros, uy * metros)

    def componentes(self, dx: float, dy: float) -> tuple[float, float]:
        """(hacia la izquierda, hacia el fondo) de un desplazamiento del dibujo."""
        return (dx * self.izquierda[0] + dy * self.izquierda[1], dx * self.fondo[0] + dy * self.fondo[1])


def ejes_del_lote(lote: list[tuple[float, float]], frente: int) -> Ejes:
    """Los ejes del lote a partir de su arista de frente `frente` (del vértice frente al siguiente)."""
    n = len(lote)
    (x0, y0), (x1, y1) = lote[frente % n], lote[(frente + 1) % n]
    largo = math.hypot(x1 - x0, y1 - y0)
    if largo < 1e-9:
        raise ValueError("La arista de frente del lote dibujado no tiene largo.")
    ux, uy = (x1 - x0) / largo, (y1 - y0) / largo
    fx, fy = -uy, ux  # perpendicular al frente; se da vuelta si apunta hacia la calle
    c = Polygon(lote).representative_point()
    if (c.x - (x0 + x1) / 2) * fx + (c.y - (y0 + y1) / 2) * fy < 0:
        fx, fy = -fx, -fy
    return Ejes(fondo=(fx, fy), izquierda=(-fy, fx))


def mover_huella(huella: list[tuple[float, float]], *, dx: float = 0.0, dy: float = 0.0,
                 girar: float = 0.0) -> list[tuple[float, float]]:
    """La huella desplazada (dx, dy) y girada `girar` grados (antihorario) en torno a su centro, en el mismo orden
    de vértices (así la marca «vértice 0 = vértice 0 de la VIT» sigue valiendo)."""
    p = Polygon(huella)
    if girar:
        p = affinity.rotate(p, girar, origin=p.centroid)
    p = affinity.translate(p, dx, dy)
    return [(float(x), float(y)) for x, y in list(p.exterior.coords)[:-1]]


# --------------------------------------------------------------------------- el movimiento pedido


@dataclass(frozen=True)
class Movimiento:
    tipo: str  # direccion | girar | desplazar | mejor
    direccion: str = ""
    metros: float = 0.0
    dx: float = 0.0
    dy: float = 0.0
    grados: float = 0.0

    def texto(self) -> str:
        if self.tipo == "direccion":
            return f"{fm(self.metros)} " + {"izquierda": "a la izquierda", "derecha": "a la derecha",
                                             "fondo": "hacia el fondo", "calle": "hacia la calle"}[self.direccion]
        if self.tipo == "girar":
            return f"girada {num_es(self.grados, 0)}°"
        if self.tipo == "desplazar":
            return f"desplazada {fm(math.hypot(self.dx, self.dy))}"
        return "a la mejor posición"


def _numero(v: Any, que: str, *, minimo: float | None = None, maximo: float = MAX_METROS) -> float:
    from puente import ErrorPedido

    if isinstance(v, bool) or v is None:
        raise ErrorPedido(f"{que} debe ser un número.")
    try:
        x = float(str(v).replace(",", ".")) if isinstance(v, str) else float(v)
    except (TypeError, ValueError) as e:
        raise ErrorPedido(f"{que} debe ser un número.") from e
    if not math.isfinite(x) or abs(x) > maximo:
        raise ErrorPedido(f"{que} debe ser un número entre -{num_es(maximo, 0)} y {num_es(maximo, 0)}.")
    if minimo is not None and x <= minimo:
        raise ErrorPedido(f"{que} debe ser mayor que {num_es(minimo, 0)}.")
    return x


def movimiento_de(v: Any) -> Movimiento:
    """El movimiento del pedido de AutoCAD, validado."""
    from puente import ErrorPedido

    if not isinstance(v, dict) or not v:
        raise ErrorPedido("Falta el movimiento: dirección y metros, giro, dx y dy, o mejor.")
    if v.get("mejor") is True:
        return Movimiento("mejor")
    if "direccion" in v:
        d = str(v["direccion"]).strip().lower()
        if d not in DIRECCIONES:
            raise ErrorPedido(f"Dirección desconocida «{d}»: use izquierda, derecha, fondo o calle.")
        return Movimiento("direccion", direccion=d, metros=_numero(v.get("metros", 1), "El paso (metros)", minimo=0.0))
    if "girar" in v:
        return Movimiento("girar", grados=_numero(v["girar"], "El giro (grados)", maximo=360.0))
    if "dx" in v or "dy" in v:
        return Movimiento("desplazar", dx=_numero(v.get("dx", 0), "dx (metros)"), dy=_numero(v.get("dy", 0), "dy (metros)"))
    raise ErrorPedido("Movimiento desconocido: use dirección y metros, giro, dx y dy, o mejor.")


# --------------------------------------------------------------------------- la línea de comandos


def _no_cumplen(ev: Evaluacion) -> list[dict[str, Any]]:
    return [c for c in D._todos(ev) if c["estado"] == "no_cumple"]


def fuera_del_lote(ev: Evaluacion) -> bool:
    return any(c["id"] == "dentro_del_lote" for c in _no_cumplen(ev)) or not ev.emplazamiento.dentro


def motivo_corto(ev: Evaluacion) -> str:
    """Por qué: la primera falla con sus cifras y el nombre de las demás; o el motivo de la demo si cabe."""
    if ev.veredicto != "no_cabe":
        return D.motivo(ev)
    fallas = D._fallas(ev, 1)
    if not fallas:
        return D.motivo(ev)
    otras = [c["titulo"].split(" (")[0].lower() for c in _no_cumplen(ev)][1:]
    otras = list(dict.fromkeys(o for o in otras if not fallas[0].startswith(o)))
    return fallas[0] + (f"; también {', '.join(otras)}" if otras else "")


def respecto_de_la_mejor(ev: Evaluacion, mejor: Evaluacion, ejes: Ejes) -> str:
    """«quedó a 4 m a la izquierda de la mejor posición» (en los términos del lote), o «está en la mejor posición»."""
    a, b = ev.emplazamiento.huella.centroid, mejor.emplazamiento.huella.centroid
    izq, fondo = ejes.componentes(a.x - b.x, a.y - b.y)
    partes = []
    if abs(izq) >= 0.05:
        partes.append(f"{fm(abs(izq))} a la {'izquierda' if izq > 0 else 'derecha'}")
    if abs(fondo) >= 0.05:
        partes.append(f"{fm(abs(fondo))} hacia {'el fondo' if fondo > 0 else 'la calle'}")
    giro = norm_angulo(ev.emplazamiento.rotacion_grados - mejor.emplazamiento.rotacion_grados)
    giro = giro - 360 if giro > 180 else giro
    girada = f"girada {num_es(abs(giro), 0)}°" if abs(giro) >= 1 else ""
    if not partes:
        return f"quedó {girada} respecto de la mejor posición" if girada else "está en la mejor posición"
    return f"quedó {girada + ' y ' if girada else ''}a {' y '.join(partes)} de la mejor posición"


def linea(ev: Evaluacion, cola: str = "") -> str:
    """UNA línea: el veredicto, por qué y (opcional) dónde quedó."""
    out = f"{D._veredicto(ev.veredicto)} · {motivo_corto(ev)}"
    return f"{out} · {cola}" if cola else out


def _a_la_vista(vista: Any, huella: Polygon) -> bool:
    """¿La casa queda dentro de lo que se ve en AutoCAD? `vista`: las 4 esquinas de la pantalla en el dibujo."""
    try:
        pts = [(float(p[0]), float(p[1])) for p in vista]
        v = Polygon(pts)
    except (TypeError, ValueError, IndexError):
        return False
    if len(pts) < 3 or not v.is_valid or v.area <= 0:
        return False
    x0, y0, x1, y1 = v.bounds
    return v.buffer(-MARGEN_VISTA * max(x1 - x0, y1 - y0)).contains(huella)


# --------------------------------------------------------------------------- el pedido «mover»


def atender(pu: "Puente", pedido: dict[str, Any], regimen: str) -> "Respuesta":
    """Mueve la casa dibujada, la verifica como NBVERIFICA y contesta la lámina con una sola línea."""
    from puente import ErrorPedido, Respuesta, _falla, _puntos

    mov = movimiento_de(pedido.get("mover"))
    if mov.tipo == "mejor":
        if not pedido.get("vit") or not pedido.get("lote"):
            raise ErrorPedido("Primero dibuje con NBDIBUJA: AutoCAD todavía no tiene una vivienda de NextBrick.")
        ev, otro, avisos = pu.evaluar_dibujo(pedido, regimen, mejor=True)
        if pedido.get("huella"):
            d = pu.distancia_movida(pedido["huella"], ev)
            cola = "ya estaba en la mejor posición" if d < 0.01 else f"el motor la movió {fm(d)} hasta la mejor posición"
        else:
            cola = "el motor la puso en la mejor posición"
        avisos = [a for a in avisos if not a.startswith(("La casa se movió", "La casa ya estaba"))]
        if ev.emplazamiento.modo == "mejor_esfuerzo":
            cola = "en este lote no cabe en ninguna posición: queda donde menos falla"
            avisos = avisos[1:]
        resto = avisos
    else:
        if not pedido.get("huella") or not pedido.get("lote_poligono"):
            if not pedido.get("vit"):
                raise ErrorPedido("Primero dibuje con NBDIBUJA: AutoCAD todavía no tiene una vivienda de NextBrick.")
            raise ErrorPedido("AutoCAD no pudo leer la casa dibujada (no está, está repetida o abierta; la línea de "
                              "comandos dice qué pasa). «Mejor» (NBMEJOR) la vuelve a poner.")
        lote_pts = _puntos(pedido["lote_poligono"], "el lote")
        huella = _puntos(pedido["huella"], "la huella")
        vit, lote = pu._deducir(pedido, lote_pts, huella)
        frente = pedido.get("frente_arista")
        frente = int(frente) if frente is not None else pu.datos.lote(lote).frente_arista
        ejes = ejes_del_lote(lote_pts, frente)
        if mov.tipo == "direccion":
            dx, dy = ejes.vector(mov.direccion, mov.metros)
            nueva = mover_huella(huella, dx=dx, dy=dy)
        elif mov.tipo == "girar":
            nueva = mover_huella(huella, girar=mov.grados)
        else:
            nueva = mover_huella(huella, dx=mov.dx, dy=mov.dy)
        pedido = {**pedido, "vit": vit, "lote": lote, "frente_arista": frente, "huella": [list(p) for p in nueva]}
        ev, otro, avisos = pu.evaluar_dibujado(pedido, regimen)
        # «En otra posición… NBMEJOR» ya lo dice la cola de la línea
        resto = [a for a in avisos if "NBMEJOR mueve la casa" not in a]
        cola = ""
        # «FALTAN DATOS» no depende de dónde está la casa: ahí no se habla de la mejor posición
        if ev.veredicto == "no_cabe":
            mejor = pu.evaluar_dibujo(pedido, regimen, mejor=True)[0]
            if mejor.veredicto in CABEN:
                cola = respecto_de_la_mejor(ev, mejor, ejes)
            elif mejor.veredicto == "no_cabe":
                cola = "en este lote no cabe en ninguna posición"
        if fuera_del_lote(ev):
            cola = "; ".join(c for c in (cola, "«Mejor» la devuelve") if c)
    texto = linea(ev, cola)
    lineas = [texto] + [f"  aviso: {a}" for a in resto]
    dib = V.dibujo_vivo(ev, id_=pedido["id"], accion="mover", otro=otro, avisos=resto,
                        encuadrar=not _a_la_vista(pedido.get("vista"), ev.emplazamiento.huella),
                        extra={"lineas": lineas, "linea": texto, "movimiento": mov.texto()})
    info = pu._info(ev, pedido, dib)
    info.update(linea=texto, movimiento=mov.texto(), lineas=lineas)
    v = ev.verificacion
    resumen = (f"{'mover':<15} {mov.texto()} en {v.lote.id} · {V.REGIMEN_CORTO[ev.regimen]} → "
               f"{pu._veredicto_c(ev.veredicto)}" + _falla(dib) + pu._c(f" · {dib.entidades} entidades", "gris"))
    return Respuesta(dib.programa, info, resumen)


def args_pendiente(cuerpo: dict[str, Any]) -> tuple[list[str], dict[str, Any]]:
    """Del cuerpo de POST /autocad/mover a los argumentos de pendiente.lsp y a lo que se anota del pedido.

    {dx_m, dy_m} → ["desplazar", dx, dy] · {direccion, metros?} → ["direccion", d, m] · {mejor: true} → ["mejor"]."""
    from puente import ErrorPedido

    formas = [k for k, campos in (("desplazar", ("dx_m", "dy_m")), ("direccion", ("direccion", "metros")),
                                  ("mejor", ("mejor",))) if any(c in cuerpo for c in campos)]
    if len(formas) != 1:
        raise ErrorPedido("Use una sola forma: {dx_m, dy_m}, {direccion, metros} o {mejor: true}.")
    if formas[0] == "mejor":
        if cuerpo["mejor"] is not True:
            raise ErrorPedido("«mejor» debe ser true.")
        return ["mejor"], {"mejor": True}
    if formas[0] == "direccion":
        d = cuerpo.get("direccion")
        if not isinstance(d, str) or d not in DIRECCIONES:
            raise ErrorPedido("Dirección desconocida: use izquierda, derecha, fondo o calle.")
        m = _numero(cuerpo.get("metros", 1), "metros", minimo=0.0)
        return ["direccion", d, f"{m:.4f}"], {"direccion": d, "metros": m}
    dx = _numero(cuerpo.get("dx_m", 0), "dx_m")
    dy = _numero(cuerpo.get("dy_m", 0), "dy_m")
    return ["desplazar", f"{dx:.4f}", f"{dy:.4f}"], {"dx_m": dx, "dy_m": dy}
