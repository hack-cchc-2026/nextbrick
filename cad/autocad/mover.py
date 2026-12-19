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

Debajo, otra línea dice qué cambió con ese paso (el motor verifica la casa antes y después):

      antes → ahora: distancia a los vecinos 4,21 m → 3,21 m (mín. 4 m) · ya no cumple

Y lo que no se arregla moviendo la casa lo decide el motor, no una lista fija (`alcance`): se evalúa la casa en la
mejor posición que encuentra el motor y en otras de prueba; lo que falla en todas con el mismo valor no depende de
dónde esté (uso de suelo, densidad…). Al entrar a NBMUEVE ({"ver": true}) el puente contesta solo dos mensajes: el
veredicto de partida y si en ese lote cabe en alguna posición («En este lote no cabe en ninguna posición: uso de suelo
y densidad no dependen de dónde esté la vivienda…»). Mientras se mueve, una franja corta arriba de la lámina (capa
NB-MUEVE, dentro del margen) repite el paso, el veredicto y el cambio; se borra con el próximo dibujo de NextBrick.

Si la casa sigue a la vista después de moverla, el dibujo no se encuadra de nuevo (se respeta el zoom del usuario).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from nextbrick_cad.dxf import ESTILO_TEXTO, VAR_ESCALA, _titulo_corto
from nextbrick_cad.emplazar import Posicion
from nextbrick_cad.formato import m as fm
from nextbrick_cad.formato import num_es
from nextbrick_cad.geometria import norm_angulo
from nextbrick_cad.motor import Evaluacion, evaluar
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
PRUEBA_M = 3.0  # posiciones de prueba: la mejor del motor, y corrida esto a la izquierda, a la derecha y al fondo
CAPA_MUEVE = "NB-MUEVE"
CAPAS_MUEVE = {CAPA_MUEVE: (30, 25, "NBMUEVE: el último paso y qué cambió (se borra con el próximo dibujo)")}
REGIMEN_TXT = {"general": "la norma general", "art_6_2_9": "densificación predial (art. 6.2.9)"}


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
    if v.get("ver") is True:  # al entrar a NBMUEVE: solo el veredicto de partida y si cabe en alguna posición
        return Movimiento("ver")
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
    otras = [_nombre(c) for c in _no_cumplen(ev)][1:]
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


# --------------------------------------------------------------------------- qué cambió, y qué no depende de la posición


def _nombre(c: dict[str, Any]) -> str:
    """«distancia a los vecinos», «uso de suelo», «densidad»: el título corto del chequeo, en minúsculas."""
    return _titulo_corto(c).split(":")[0].strip().lower()


def _y(nombres: list[str] | tuple[str, ...]) -> str:
    n = list(nombres)
    return n[0] if len(n) == 1 else ", ".join(n[:-1]) + " y " + n[-1]


def _todos_por_id(ev: Evaluacion) -> dict[str, dict[str, Any]]:
    return {c["id"]: c for c in D._todos(ev)}


def _mismo(a: Any, b: Any) -> bool:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return abs(float(a) - float(b)) < 1e-6
    return a == b


@dataclass(frozen=True)
class Alcance:
    """Lo que dice el motor del lote entero, para esta VIT y este régimen: si cabe en alguna posición y qué falla
    esté donde esté la casa. No depende de dónde está dibujada (por eso se calcula una vez por lote y régimen)."""

    regimen: str
    mejor: Evaluacion  # la mejor posición que encuentra el motor (la de NBMEJOR)
    cabe_en_alguna: bool
    fijas: tuple[str, ...]  # fallan en todas las posiciones probadas, con el mismo valor: no dependen de dónde esté
    en_todas: tuple[str, ...]  # fallan en todas las posiciones probadas (también en la mejor), pero cambian con ella
    otro_regimen: str
    otro_cabe: bool  # con el otro régimen, el motor sí encuentra dónde cabe

    def frase(self) -> str:
        """La frase para quien mueve la casa: si en este lote cabe en alguna posición, y si no, por qué."""
        if self.cabe_en_alguna:
            return "En este lote sí cabe: «Mejor» (M) la lleva a la mejor posición que encuentra el motor."
        if self.mejor.veredicto == "faltan_datos":
            return ("En este lote faltan datos del plan regulador para decidir: moverla no cambia el veredicto. "
                    "Pruebe otro lote (NBLOTE).")
        razones = []
        if self.fijas:
            razones.append(f"{_y(self.fijas)} no {'dependen' if len(self.fijas) > 1 else 'depende'} de dónde esté "
                           "la vivienda")
        if self.en_todas:
            razones.append(f"{_y(self.en_todas)} no {'alcanzan' if len(self.en_todas) > 1 else 'alcanza'} ni en la "
                           "mejor posición que encuentra el motor")
        base = "En este lote no cabe en ninguna posición"
        if self.otro_cabe:
            base += f" con {REGIMEN_TXT[self.regimen]}"
        texto = base + (": " + "; y ".join(razones) if razones else "") + "."
        if self.otro_cabe:
            return texto + f" Con {REGIMEN_TXT[self.otro_regimen]} sí cabe: NBREGIMEN cambia el régimen."
        return texto + f" Pruebe otro lote (NBLOTE): con {REGIMEN_TXT[self.otro_regimen]} tampoco cabe."


def alcance(pu: "Puente", vit: str, lote: str, regimen: str) -> Alcance:
    """Lo decide el motor, no una lista fija: la casa se evalúa en la mejor posición que encuentra (NBMEJOR) y
    corrida PRUEBA_M a la izquierda, a la derecha y hacia el fondo. Lo que no cumple en todas, con el mismo valor,
    no depende de la posición (uso de suelo, densidad); lo que no cumple en todas pero cambia, no se arregla
    moviéndola (en un lote angosto, la distancia a los vecinos). Se guarda por VIT, lote y régimen."""
    cache: dict[tuple[str, str, str], Alcance] = pu.__dict__.setdefault("_alcances", {})
    clave = (vit, lote, regimen)
    if clave in cache:
        return cache[clave]
    datos = pu.datos
    mejor = evaluar(datos, vit, lote, regimen=regimen)
    assert isinstance(mejor, Evaluacion)
    lo = datos.lote(lote)
    ejes = ejes_del_lote([(float(x), float(y)) for x, y in lo.poligono], lo.frente_arista)
    e = mejor.emplazamiento
    muestras = [mejor]
    for d in ("izquierda", "derecha", "fondo"):
        dx, dy = ejes.vector(d, PRUEBA_M)
        ev = evaluar(datos, vit, lote, regimen=regimen, posicion=Posicion(e.origen[0] + dx, e.origen[1] + dy,
                                                                          e.rotacion_grados))
        assert isinstance(ev, Evaluacion)
        muestras.append(ev)
    por_muestra = [_todos_por_id(m) for m in muestras]
    fijas: list[str] = []
    en_todas: list[str] = []
    for cid, c in por_muestra[0].items():
        if c["estado"] != "no_cumple":
            continue
        otros = [m.get(cid) for m in por_muestra[1:]]
        if any(o is None or o["estado"] != "no_cumple" for o in otros):
            continue
        nombre = _nombre(c)
        destino = fijas if all(_mismo(o["valor"], c["valor"]) for o in otros) else en_todas  # type: ignore[index]
        if nombre not in destino:
            destino.append(nombre)
    from puente import OTRO

    otro = evaluar(datos, vit, lote, regimen=OTRO[regimen])
    a = Alcance(regimen=regimen, mejor=mejor, cabe_en_alguna=mejor.veredicto in CABEN, fijas=tuple(fijas),
                en_todas=tuple(en_todas), otro_regimen=OTRO[regimen],
                otro_cabe=isinstance(otro, Evaluacion) and otro.veredicto in CABEN)
    cache[clave] = a
    return a


def _valor(c: dict[str, Any], v: Any) -> str:
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return str(v)
    u = c.get("unidad")
    if u == "m":
        return f"cruza el deslinde {fm(-float(v))}" if float(v) < 0 and c.get("id") in ("distanciamientos", "antejardin") \
            else fm(float(v))
    if u == "coeficiente":
        return num_es(float(v), 2)
    if u in ("viviendas", "pisos", "zona"):
        return num_es(float(v), 0)
    return f"{num_es(float(v), 2)} {({'m2': 'm²'}).get(str(u), str(u or ''))}".rstrip()


def _numerico(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _limite(c: dict[str, Any]) -> str:
    """« (mín. 4 m)» o « (máx. 0,6)», según de qué lado del límite cumple; "" si no hay un número."""
    v, lim = c.get("valor"), c.get("limite")
    if not (_numerico(v) and _numerico(lim)):
        return ""
    cumple = c["estado"] != "no_cumple"
    minimo = (float(v) >= float(lim)) == cumple
    return f" ({'mín.' if minimo else 'máx.'} {_valor(c, lim)})"


def _relativo(a: Any, b: Any) -> float:
    if not (_numerico(a) and _numerico(b)):
        return 0.0
    return abs(float(b) - float(a)) / max(abs(float(a)), abs(float(b)), 1e-9)


def cambio(antes: Evaluacion | None, ahora: Evaluacion, n: int = 2) -> str:
    """«distancia a los vecinos 4,21 m → 3,21 m (mín. 4 m) · ya no cumple»: lo que cambió con el paso, hasta `n`
    chequeos: primero los que pasaron a cumplir o a fallar, después los que fallan, y por último los que siguen
    cumpliendo pero cambiaron bastante (más de un 2 %). Si lo medido no cambia pero sí lo exigido (la rasante en otro
    lugar), se dice lo exigido. "" si no cambió nada que importe."""
    if antes is None:
        return ""
    a, b = _todos_por_id(antes), _todos_por_id(ahora)
    cambios: list[tuple[int, float, str]] = []
    for cid, c in b.items():
        p = a.get(cid)
        if p is None or c["estado"] not in ("cumple", "no_cumple") or p["estado"] not in ("cumple", "no_cumple"):
            continue
        dv, dl = _relativo(p["valor"], c["valor"]), _relativo(p["limite"], c["limite"])
        if p["estado"] == c["estado"] and dv < 1e-9 and dl < 1e-9:
            continue
        if p["estado"] != c["estado"]:
            est, orden = ("ahora cumple" if c["estado"] == "cumple" else "ya no cumple"), 0
        elif c["estado"] == "no_cumple":
            est, orden = "no cumple", 1
        else:
            est, orden = "cumple", 2
            if max(dv, dl) < 0.02:
                continue
        if dv < 1e-9 and dl >= 1e-9 and _numerico(c["limite"]):  # lo exigido cambió con el lugar (la rasante)
            verbo = "exige" if _limite(c).startswith(" (mín.") else "permite"
            texto = (f"{_nombre(c)}: {verbo} {_valor(c, p['limite'])} → {_valor(c, c['limite'])} "
                     f"(la casa: {_valor(c, c['valor'])}) · {est}")
        else:
            texto = f"{_nombre(c)} {_valor(c, p['valor'])} → {_valor(c, c['valor'])}{_limite(c)} · {est}"
        cambios.append((orden, -max(dv, dl), texto))
    cambios.sort(key=lambda x: (x[0], x[1]))
    return "; ".join(t for _, _, t in cambios[:n])


def resumen_al_entrar(pu: "Puente", pedido: dict[str, Any], regimen: str) -> tuple[list[str], dict[str, Any]]:
    """Al entrar a NBMUEVE: el veredicto de la casa tal como está y si en este lote cabe en alguna posición."""
    from puente import ErrorPedido

    if not pedido.get("vit") or not pedido.get("lote"):
        raise ErrorPedido("Primero dibuje con NBDIBUJA: AutoCAD todavía no tiene una vivienda de NextBrick.")
    alc = alcance(pu, str(pedido["vit"]), str(pedido["lote"]), regimen)
    if pedido.get("huella") and pedido.get("lote_poligono"):
        ev = pu.evaluar_dibujado(pedido, regimen)[0]
        primera = f"Así está ahora: {linea(ev)}."
        if alc.cabe_en_alguna and ev.veredicto in CABEN:
            segunda = "Cabe donde está; en cada paso el motor la vuelve a verificar."
        elif alc.cabe_en_alguna:
            lo = pu.datos.lote(str(pedido["lote"]))
            ejes = ejes_del_lote(_pts(pedido["lote_poligono"]), int(pedido.get("frente_arista") or lo.frente_arista))
            donde = respecto_de_la_mejor(ev, alc.mejor, ejes).replace("quedó ", "está ")
            segunda = f"En este lote sí cabe: {donde}; «Mejor» (M) la lleva ahí."
        else:
            segunda = alc.frase()
    else:
        primera = "No encuentro la casa dibujada: «Mejor» (M) la vuelve a poner."
        segunda = alc.frase()
    info = {"fijo": None if alc.cabe_en_alguna else alc.frase(), "cabe_en_alguna": alc.cabe_en_alguna}
    return [primera, segunda], info


def _pts(v: Any) -> list[tuple[float, float]]:
    from puente import _puntos

    return _puntos(v, "el lote")


def franja(paso: str, fija: str | None):
    """Una franja corta arriba de la lámina, dentro de su margen (capa NB-MUEVE): el paso, el veredicto y qué cambió;
    y, si en este lote no cabe en ninguna posición, por qué. No cambia el encuadre."""
    def decorar(doc: Any, caja: tuple[float, float, float, float]) -> None:
        x0, y0, x1, y1 = caja
        cv = doc.header.custom_vars
        k = (int(cv.get(VAR_ESCALA)) if cv.has_tag(VAR_ESCALA) else 250) / 1000.0  # metros por mm de lámina
        banda = V.MARGEN_ZONA * max(x1 - x0, y1 - y0)
        h = min(2.4 * k, banda * 0.3)
        msp = doc.modelspace()
        for txt, y, color in ((paso, y1 + banda * 0.55, 30), (fija or "", y1 + banda * 0.15, 7)):
            if not txt:
                continue
            t = msp.add_text(txt, height=D._ajustado(txt, h, x1 - x0),
                             dxfattribs={"layer": CAPA_MUEVE, "color": color, "style": ESTILO_TEXTO})
            t.set_placement((x0, y))
        return None
    return decorar


# --------------------------------------------------------------------------- el pedido «mover»


def atender(pu: "Puente", pedido: dict[str, Any], regimen: str) -> "Respuesta":
    """Mueve la casa dibujada, la verifica como NBVERIFICA y contesta la lámina con su línea y qué cambió."""
    from puente import ErrorPedido, Respuesta, _falla, _puntos

    mov = movimiento_de(pedido.get("mover"))
    if mov.tipo == "ver":  # al entrar a NBMUEVE: dos mensajes, sin dibujar
        lineas, info = resumen_al_entrar(pu, pedido, regimen)
        prog = E.Programa(pedido["id"], "mover · al entrar")
        for t in lineas:
            prog.mensaje(t)
        return Respuesta(prog.texto(), {}, f"{'mover':<15} al entrar en {pedido.get('lote')}: {lineas[0]}")
    antes: Evaluacion | None = None
    if mov.tipo == "mejor":
        if not pedido.get("vit") or not pedido.get("lote"):
            raise ErrorPedido("Primero dibuje con NBDIBUJA: AutoCAD todavía no tiene una vivienda de NextBrick.")
        if pedido.get("huella") and pedido.get("lote_poligono"):
            antes = pu.evaluar_dibujado(pedido, regimen)[0]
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
        base = {**pedido, "vit": vit, "lote": lote, "frente_arista": frente}
        antes = pu.evaluar_dibujado(base, regimen)[0]  # la casa antes del paso: para decir qué cambió
        pedido = {**base, "huella": [list(p) for p in nueva]}
        ev, otro, avisos = pu.evaluar_dibujado(pedido, regimen)
        # «En otra posición… NBMEJOR» ya lo dice la cola de la línea
        resto = [a for a in avisos if "NBMEJOR mueve la casa" not in a]
        cola = ""
        # «FALTAN DATOS» no depende de dónde está la casa: ahí no se habla de la mejor posición
        if ev.veredicto == "no_cabe":
            mejor = alcance(pu, vit, lote, regimen).mejor
            if mejor.veredicto in CABEN:
                cola = respecto_de_la_mejor(ev, mejor, ejes)
            elif mejor.veredicto == "no_cabe":
                cola = "en este lote no cabe en ninguna posición"
        if fuera_del_lote(ev):
            cola = "; ".join(c for c in (cola, "«Mejor» la devuelve") if c)
    v = ev.verificacion
    alc = alcance(pu, v.vit.id, v.lote.id, regimen)
    fijo = None if alc.cabe_en_alguna else alc.frase()
    texto = linea(ev, cola)
    hubo = cambio(antes, ev)
    lineas = [texto]
    if antes is not None:
        lineas.append(f"  antes → ahora: {hubo}" if hubo else "  antes → ahora: ninguna medida cambió con este paso")
    lineas += [f"  aviso: {a}" for a in resto]
    decorar = None
    if not pedido.get("en_demo"):  # en NBDEMO («Hazlo tú») ya está la franja de la escena
        arriba = f"NBMUEVE · {mov.texto()} · {D._veredicto(ev.veredicto)}" + (f" · {hubo}" if hubo else "")
        decorar = franja(arriba, fijo)
    dib = V.dibujo_vivo(ev, id_=pedido["id"], accion="mover", otro=otro, avisos=resto, decorar=decorar,
                        capas_extra=CAPAS_MUEVE if decorar else None,
                        encuadrar=not _a_la_vista(pedido.get("vista"), ev.emplazamiento.huella),
                        extra={"lineas": lineas, "linea": texto, "movimiento": mov.texto(), "cambio": hubo or None,
                               "fijo": fijo, "cabe_en_alguna": alc.cabe_en_alguna})
    info = pu._info(ev, pedido, dib)
    info.update(linea=texto, movimiento=mov.texto(), lineas=lineas, cambio=hubo or None, fijo=fijo,
                cabe_en_alguna=alc.cabe_en_alguna)
    resumen = (f"{'mover':<15} {mov.texto()} en {v.lote.id} · {V.REGIMEN_CORTO[ev.regimen]} → "
               f"{pu._veredicto_c(ev.veredicto)}" + _falla(dib) + (f" · {hubo}" if hubo else "")
               + pu._c(f" · {dib.entidades} entidades", "gris"))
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
