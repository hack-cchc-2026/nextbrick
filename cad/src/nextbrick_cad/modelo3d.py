"""Del juego de planos al edificio en 3D, con el material de cada pieza y la cubicación por material.

`construir(proyecto)` levanta la planta tipo con las alturas del corte y devuelve el modelo como JSON:

    materiales   catálogo: nombre, unidad, color, capa del DXF 3D y partidas del presupuesto que lo pagan
    plantas      las piezas de cada planta (tipo y subterráneo), con z relativa al NPT de su nivel
    niveles      cada nivel del edificio: qué planta usa, su NPT y su desplazamiento en planta
    sueltas      piezas que no se repiten por nivel (la losa de cubierta, las verticales de los shafts)
    supuestos    lo que el plano no trae y hubo que suponer para dibujar (se dice cuál y con qué valor)

Cada pieza es un `prisma` (polígono en planta entre dos alturas), un `tubo` (polilínea con diámetro) o un
`cilindro`. Lleva `cant`, su cantidad en la unidad de su material; las piezas `esquematico` se dibujan pero
no se cubican (el plano no da su medida).

`cubicar(modelo)` suma por material y `comparar(proyecto)` contrasta con el presupuesto de dos maneras:
parámetro por parámetro (lo que mide el plano contra la hoja «Parámetros») y partida por partida, recalculando
el criterio de cubicación del propio presupuesto con las medidas del plano.
"""

from __future__ import annotations

import ast
import math
import operator
from typing import Any

from .formato import num_es
from .planos import Muro, Planos, Vano, largo_muros, medidas
from .proyectos import Proyecto

# Lo que el plano no dice y se supone para poder dibujar. Todo sale en `modelo["supuestos"]`.
ANTEPECHO, DINTEL = 0.50, 2.10        # m sobre el piso: alto de las ventanas
ALTO_PUERTA = 2.10
ESPESOR_TABIQUE = 0.09                # montante de 60 mm + yeso-cartón de 15 mm por lado (hoja APU, «TB»)
ESPESOR_PISO = 0.02
ANCHO_PELDANO = 0.28

MATERIALES: list[dict[str, Any]] = [
    {"id": "hormigon_muros", "nombre": "Hormigón armado H30 · muros", "grupo": "Obra gruesa", "unidad": "m3",
     "color": "#9BA1A8", "aci": 8, "capa": "NB3D-HORMIGON-MUROS", "partidas": ["3.3", "3.4", "3.7", "3.8"]},
    {"id": "hormigon_losas", "nombre": "Hormigón armado H30 · losas", "grupo": "Obra gruesa", "unidad": "m3",
     "color": "#C2C6CB", "aci": 9, "capa": "NB3D-HORMIGON-LOSAS", "partidas": ["3.5", "3.9"]},
    {"id": "radier", "nombre": "Radier de hormigón H25", "grupo": "Obra gruesa", "unidad": "m2",
     "color": "#8E8A84", "aci": 252, "capa": "NB3D-RADIER", "partidas": ["3.6"]},
    {"id": "escalera", "nombre": "Escalera de hormigón armado", "grupo": "Obra gruesa", "unidad": "un",
     "color": "#A9AEB4", "aci": 253, "capa": "NB3D-ESCALERA", "partidas": []},
    {"id": "nucleo", "nombre": "Shafts y cajas de ascensor", "grupo": "Obra gruesa", "unidad": "un",
     "color": "#6E7379", "aci": 251, "capa": "NB3D-NUCLEO", "partidas": [], "opacidad": 0.35},
    {"id": "tabique", "nombre": "Tabique volcometal con yeso-cartón", "grupo": "Terminaciones", "unidad": "m2",
     "color": "#EFE7DA", "aci": 51, "capa": "NB3D-TABIQUE", "partidas": ["4.1"]},
    {"id": "vidrio", "nombre": "Ventana de PVC con termopanel", "grupo": "Terminaciones", "unidad": "m2",
     "color": "#7CC4E8", "aci": 141, "capa": "NB3D-VENTANA", "partidas": ["4.10"], "opacidad": 0.45},
    {"id": "puerta", "nombre": "Puerta de acceso a departamento", "grupo": "Terminaciones", "unidad": "un",
     "color": "#A26A3C", "aci": 32, "capa": "NB3D-PUERTA", "partidas": ["4.11"]},
    {"id": "piso_humedo", "nombre": "Porcelanato · baños y cocinas", "grupo": "Terminaciones", "unidad": "m2",
     "color": "#D5DEE3", "aci": 254, "capa": "NB3D-PISO-HUMEDO", "partidas": ["4.4"]},
    {"id": "piso_seco", "nombre": "Piso fotolaminado · recintos secos", "grupo": "Terminaciones", "unidad": "m2",
     "color": "#C9A57B", "aci": 42, "capa": "NB3D-PISO-SECO", "partidas": ["4.5"]},
    {"id": "piso_pasillo", "nombre": "Porcelanato · pasillos", "grupo": "Terminaciones", "unidad": "m2",
     "color": "#B8B2A7", "aci": 253, "capa": "NB3D-PISO-PASILLO", "partidas": ["4.6"]},
    {"id": "baranda", "nombre": "Baranda metálica", "grupo": "Terminaciones", "unidad": "m",
     "color": "#3C434B", "aci": 250, "capa": "NB3D-BARANDA", "partidas": []},
    {"id": "agua_fria", "nombre": "Agua fría · PPR", "grupo": "Instalación sanitaria", "unidad": "m",
     "color": "#2F6FDE", "aci": 5, "capa": "NB3D-AGUA-FRIA", "partidas": []},
    {"id": "agua_caliente", "nombre": "Agua caliente · PPR", "grupo": "Instalación sanitaria", "unidad": "m",
     "color": "#D62828", "aci": 1, "capa": "NB3D-AGUA-CALIENTE", "partidas": []},
    {"id": "alcantarillado", "nombre": "Alcantarillado · PVC sanitario", "grupo": "Instalación sanitaria", "unidad": "m",
     "color": "#8B5A2B", "aci": 34, "capa": "NB3D-ALCANTARILLADO", "partidas": []},
    {"id": "artefacto", "nombre": "Artefactos sanitarios", "grupo": "Instalación sanitaria", "unidad": "un",
     "color": "#FFFFFF", "aci": 7, "capa": "NB3D-ARTEFACTO", "partidas": []},
    {"id": "canalizacion", "nombre": "Canalización eléctrica · conduit de PVC", "grupo": "Instalación eléctrica",
     "unidad": "m", "color": "#2E8B57", "aci": 3, "capa": "NB3D-CANALIZACION", "partidas": []},
    {"id": "luminaria", "nombre": "Centros de luz", "grupo": "Instalación eléctrica", "unidad": "un",
     "color": "#F2B134", "aci": 2, "capa": "NB3D-LUMINARIA", "partidas": []},
    {"id": "enchufe", "nombre": "Enchufes", "grupo": "Instalación eléctrica", "unidad": "un",
     "color": "#C4502F", "aci": 30, "capa": "NB3D-ENCHUFE", "partidas": []},
    {"id": "tablero", "nombre": "Tableros de departamento", "grupo": "Instalación eléctrica", "unidad": "un",
     "color": "#7A3DB8", "aci": 6, "capa": "NB3D-TABLERO", "partidas": []},
    {"id": "estacionamiento", "nombre": "Estacionamientos y bodegas", "grupo": "Subterráneo", "unidad": "un",
     "color": "#4A5058", "aci": 250, "capa": "NB3D-ESTACIONAMIENTO", "partidas": []},
]
MATERIAL = {m["id"]: m for m in MATERIALES}
UNIDAD_TXT = {"m3": "m³", "m2": "m²", "m": "m", "un": "un", "kg": "kg", "ml": "m", "gl": "gl", "mes": "mes"}


def _r(v: float, n: int = 3) -> float:
    return round(float(v), n)


def _rect(c) -> list[list[float]]:
    return [[_r(c[0]), _r(c[1])], [_r(c[2]), _r(c[1])], [_r(c[2]), _r(c[3])], [_r(c[0]), _r(c[3])]]


def _area(pts) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))) / 2


def _prisma(tipo: str, material: str, pts, z0: float, z1: float, *, cant: float | None = None, **extra) -> dict[str, Any]:
    pts = [[_r(p[0]), _r(p[1])] for p in pts]
    unidad = MATERIAL[material]["unidad"]
    if cant is None:
        a = _area(pts)
        cant = a * (z1 - z0) if unidad == "m3" else a if unidad == "m2" else 1.0
    return {"tipo": tipo, "material": material, "forma": "prisma", "puntos": pts, "z0": _r(z0), "z1": _r(z1),
            "cant": _r(cant, 4), **extra}


def _tubo(tipo: str, material: str, pts3, diametro: float, **extra) -> dict[str, Any]:
    largo = sum(math.dist(a, b) for a, b in zip(pts3, pts3[1:]))
    return {"tipo": tipo, "material": material, "forma": "tubo", "puntos": [[_r(c) for c in p] for p in pts3],
            "diametro": diametro, "cant": _r(largo, 4), **extra}


def _cilindro(tipo: str, material: str, x: float, y: float, radio: float, z0: float, z1: float, **extra) -> dict[str, Any]:
    return {"tipo": tipo, "material": material, "forma": "cilindro", "centro": [_r(x), _r(y)], "radio": radio,
            "z0": _r(z0), "z1": _r(z1), "cant": 1.0, **extra}


def _franja(eje, ancho: float) -> list[list[float]]:
    """El rectángulo de un tramo con espesor (un tabique, una hoja de vidrio)."""
    x0, y0, x1, y1 = eje
    largo = math.hypot(x1 - x0, y1 - y0) or 1.0
    nx, ny = -(y1 - y0) / largo * ancho / 2, (x1 - x0) / largo * ancho / 2
    return [[x0 + nx, y0 + ny], [x1 + nx, y1 + ny], [x1 - nx, y1 - ny], [x0 - nx, y0 - ny]]


# --------------------------------------------------------------------------- muros con sus vanos

def _vanos_del_muro(m: Muro, vanos: list[Vano]) -> list[tuple[float, float, Vano]]:
    """Los vanos que caen sobre el eje del muro, como tramos (desde, hasta) a lo largo del muro."""
    i = 0 if m.horizontal else 1
    fijo = m.eje[1] if m.horizontal else m.eje[0]
    res = []
    for v in vanos:
        a, b = (v.eje[0], v.eje[2]) if m.horizontal else (v.eje[1], v.eje[3])
        otro = (v.eje[1], v.eje[3]) if m.horizontal else (v.eje[0], v.eje[2])
        if max(abs(otro[0] - fijo), abs(otro[1] - fijo)) > 0.02:
            continue
        a, b = min(a, b), max(a, b)
        if a >= m.eje[i] - 0.02 and b <= m.eje[i + 2] + 0.02 and b - a > 0.05:
            res.append((a, b, v))
    return sorted(res, key=lambda t: t[0])


def _piezas_muro(m: Muro, vanos: list[Vano], z0: float, z1: float, piso: float) -> list[dict[str, Any]]:
    """El muro partido en sus vanos: paños llenos, antepechos, dinteles, vidrios y hojas de puerta."""
    c = m.caja
    tipo = "muro_perimetral" if m.perimetral else "muro_interior"
    extra = {"rotulo": m.rotulo, "espesor": m.espesor}

    def tramo(a: float, b: float, za: float, zb: float) -> dict[str, Any]:
        caja = (a, c[1], b, c[3]) if m.horizontal else (c[0], a, c[2], b)
        # el volumen usa el espesor rotulado en estructura, no el del dibujo
        largo = b - a
        return _prisma(tipo, "hormigon_muros", _rect(caja), za, zb, cant=largo * m.espesor * (zb - za), **extra)

    piezas = []
    desde = c[0] if m.horizontal else c[1]
    hasta = c[2] if m.horizontal else c[3]
    for a, b, v in _vanos_del_muro(m, vanos):
        if a > desde + 1e-6:
            piezas.append(tramo(desde, a, z0, z1))
        bajo, alto = (piso + ANTEPECHO, piso + DINTEL) if v.tipo == "ventana" else (piso, piso + ALTO_PUERTA)
        alto = min(alto, z1)
        if bajo > z0 + 1e-6:
            piezas.append(tramo(a, b, z0, bajo))
        if alto < z1 - 1e-6:
            piezas.append(tramo(a, b, alto, z1))
        eje = (a, (c[1] + c[3]) / 2, b, (c[1] + c[3]) / 2) if m.horizontal else ((c[0] + c[2]) / 2, a, (c[0] + c[2]) / 2, b)
        if v.tipo == "ventana":
            piezas.append(_prisma("ventana", "vidrio", _franja(eje, 0.04), bajo, alto, cant=(b - a) * (alto - bajo)))
        else:
            piezas.append(_prisma("puerta", "puerta", _franja(eje, 0.05), bajo, alto, cant=1.0))
        desde = b
    if hasta > desde + 1e-6:
        piezas.append(tramo(desde, hasta, z0, z1))
    return piezas


# --------------------------------------------------------------------------- plantas

def _planta_tipo(p: Planos, alto: float, e: float) -> list[dict[str, Any]]:
    """Las piezas de un piso tipo, con z relativa a su NPT. La losa de piso va aparte (cambia en el piso 1)."""
    piezas: list[dict[str, Any]] = []
    piso = e  # el piso terminado: sobre la losa
    vanos = p.ventanas + p.puertas
    for m in p.muros:
        piezas += _piezas_muro(m, vanos, e, alto, piso)
    for t in p.tabiques:
        largo = math.hypot(t[2] - t[0], t[3] - t[1])
        piezas.append(_prisma("tabique", "tabique", _franja(t, ESPESOR_TABIQUE), piso, alto, cant=largo * (alto - piso)))
    for r in p.recintos:
        piezas.append(_prisma("piso", "piso_humedo" if r.humedo else "piso_seco", r.puntos, piso, piso + ESPESOR_PISO,
                              cant=r.area, rotulo=r.nombre))
    en, cm = p.envolvente, p.caja_muros
    if en[3] > cm[3] + 0.1:
        piezas.append(_prisma("piso", "piso_pasillo", _rect((en[0], cm[3], en[2], en[3])), piso, piso + ESPESOR_PISO,
                              rotulo="Pasillo exterior"))
    if en[1] < cm[1] - 0.1:
        piezas.append(_prisma("piso", "piso_pasillo", _rect((en[0], en[1], en[2], cm[1])), piso, piso + ESPESOR_PISO,
                              rotulo="Pasillo exterior"))
    for b in p.barandas:
        largo = math.hypot(b[2] - b[0], b[3] - b[1])
        piezas.append(_prisma("baranda", "baranda", _franja(b, 0.04), piso, piso + 1.0, cant=largo))
    for caja, rot in p.nucleos:
        piezas.append(_prisma("nucleo", "nucleo", _rect(caja), piso, alto, cant=1.0, rotulo=rot))
    pelds = sorted(p.peldanos, key=lambda t: (t[1], t[0]))
    for i, t in enumerate(pelds):
        z = piso + (alto - piso) * (i + 1) / (len(pelds) + 1)
        horizontal = abs(t[3] - t[1]) < 1e-6
        eje = (t[0], t[1] + ANCHO_PELDANO / 2, t[2], t[3] + ANCHO_PELDANO / 2) if horizontal else (
            t[0] + ANCHO_PELDANO / 2, t[1], t[2] + ANCHO_PELDANO / 2, t[3])
        piezas.append(_prisma("peldano", "escalera", _franja(eje, ANCHO_PELDANO), piso, z, cant=0.0, esquematico=True))
    # instalaciones: el trazado es el del plano; la altura a la que se dibujan es esquemática
    alturas = {"agua_fria": piso + 0.10, "agua_caliente": piso + 0.16, "alcantarillado": piso + 0.05,
               "canalizacion": alto - 0.05}
    diametros = {"agua_fria": 0.04, "agua_caliente": 0.04, "alcantarillado": 0.11, "canalizacion": 0.03}
    for t in p.tuberias:
        z = alturas[t.red]
        piezas.append(_tubo("tuberia", t.red, [[x, y, z] for x, y in t.puntos], diametros[t.red]))
    for a in p.artefactos:
        piezas.append(_cilindro("artefacto", "artefacto", a.x, a.y, 0.18, piso, piso + 0.45, rotulo=a.tipo))
    for lu in p.luminarias:
        piezas.append(_cilindro("luminaria", "luminaria", lu.x, lu.y, 0.12, alto - 0.07, alto - 0.01))
    for en_ in p.enchufes:
        piezas.append(_cilindro("enchufe", "enchufe", en_.x, en_.y, 0.06, piso + 0.35, piso + 0.47))
    for t in p.tableros:
        piezas.append(_prisma("tablero", "tablero", _rect((t.x - 0.2, t.y - 0.06, t.x + 0.2, t.y + 0.06)),
                              piso + 1.3, piso + 1.8, cant=1.0, rotulo=t.rotulo))
    return piezas


def _planta_subterraneo(p: Planos, alto: float, e: float) -> list[dict[str, Any]]:
    s = p.subterraneo
    piezas: list[dict[str, Any]] = []
    for m in s.muros:
        piezas += _piezas_muro(m, [], e, alto, e)
    for c in s.nucleos:
        piezas.append(_prisma("nucleo", "nucleo", _rect(c), e, alto, cant=1.0))
    for c in s.estacionamientos:
        piezas.append(_prisma("estacionamiento", "estacionamiento", _rect((c[0] + 0.05, c[1] + 0.05, c[2] - 0.05, c[3] - 0.05)),
                              e, e + 0.01, cant=1.0))
    return piezas


def _mover(pts, dx: float, dy: float):
    return [[_r(x + dx), _r(y + dy)] for x, y in pts]


def construir(proyecto: Proyecto) -> dict[str, Any]:
    p = proyecto.planos
    if not p.pisos or p.altura_piso is None:
        raise ValueError(f"El proyecto «{proyecto.id}» no tiene un corte con niveles: no se puede levantar a 3D.")
    alto = p.altura_piso
    e = p.espesor_losa or 0.15
    dx, dy = (p.subterraneo.proyeccion_torre[:2] if p.subterraneo and p.subterraneo.proyeccion_torre else (0.0, 0.0))
    en = p.envolvente
    plantas = {"tipo": _planta_tipo(p, alto, e)}
    niveles: list[dict[str, Any]] = []
    sueltas: list[dict[str, Any]] = []
    subs = sorted(p.subterraneos, key=lambda n: n.npt)
    if subs and p.subterraneo:
        alto_s = p.altura_subterraneo or alto
        plantas["subterraneo"] = _planta_subterraneo(p, alto_s, e)
        se = p.subterraneo.envolvente
        for i, n in enumerate(subs):
            niveles.append({"id": f"S{len(subs) - i}", "nombre": n.nombre, "npt": n.npt, "tipo": "subterraneo",
                            "planta": "subterraneo", "alto": alto_s, "dx": 0.0, "dy": 0.0,
                            "losa": _prisma("losa", "radier" if i == 0 else "hormigon_losas", _rect(se), 0.0, e,
                                            rotulo="Radier" if i == 0 else "Losa de subterráneo")})
    for i, n in enumerate(p.pisos):
        if i == 0 and subs and p.subterraneo:
            losa = _prisma("losa", "hormigon_losas", _mover(_rect(p.subterraneo.envolvente), -dx, -dy), 0.0, e,
                           rotulo="Losa sobre el subterráneo")
        elif i == 0:
            losa = _prisma("losa", "radier", _rect(en), 0.0, e, rotulo="Radier")
        else:
            losa = _prisma("losa", "hormigon_losas", _rect(en), 0.0, e, rotulo="Losa")
        niveles.append({"id": f"P{i + 1}", "nombre": n.nombre, "npt": n.npt, "tipo": "piso", "planta": "tipo",
                        "alto": alto, "dx": _r(dx), "dy": _r(dy), "losa": losa})
    techo = p.cubierta.npt if p.cubierta else p.pisos[-1].npt + alto
    sueltas.append(_prisma("losa", "hormigon_losas", _mover(_rect(en), dx, dy), techo, techo + e, rotulo="Losa de cubierta"))
    base = p.pisos[0].npt
    for s in p.shafts:
        for red, corr, d in (("agua_fria", -0.12, 0.06), ("alcantarillado", 0.12, 0.11)):
            sueltas.append(_tubo("vertical", red, [[s.x + dx + corr, s.y + dy, base], [s.x + dx + corr, s.y + dy, techo]], d,
                                 esquematico=True, rotulo="Vertical del shaft"))

    supuestos = [
        {"que": "Alto de las ventanas", "valor": f"antepecho a {num_es(ANTEPECHO, 2)} m y dintel a {num_es(DINTEL, 2)} m",
         "por_que": "el juego de planos no trae elevaciones; la planta solo da el ancho de cada ventana"},
        {"que": "Alto de las puertas", "valor": f"{num_es(ALTO_PUERTA, 2)} m", "por_que": "no hay elevación ni cuadro de puertas"},
        {"que": "Espesor de los tabiques", "valor": f"{num_es(ESPESOR_TABIQUE, 2)} m",
         "por_que": "la planta dibuja el eje; el espesor sale del análisis de precio «TB» (montante de 60 mm y yeso-cartón de 15 mm por lado)"},
        {"que": "Altura de las instalaciones", "valor": "esquemática",
         "por_que": "las plantas dan el trazado, no la cota; los largos cubicados son los del trazado"},
        {"que": "Verticales de los shafts", "valor": "dibujadas, sin cubicar", "por_que": "el plano marca el shaft (SH) pero no su largo"},
        {"que": "Escalera", "valor": "dibujada, sin cubicar", "por_que": "la planta da los peldaños, no su sección"},
        {"que": "Todos los pisos usan la planta tipo", "valor": "sí", "por_que": "es lo que dice el rótulo de la planta"},
    ]
    if subs and p.subterraneo:
        supuestos.append({"que": "Espesor de las losas del subterráneo", "valor": f"{num_es(e, 2)} m, igual a la losa tipo",
                          "por_que": "el plano de estructura solo rotula la losa tipo"})
    usados = {x["material"] for pl in plantas.values() for x in pl} | {x["material"] for x in sueltas} | {
        n["losa"]["material"] for n in niveles}
    return {
        "proyecto": proyecto.ficha(),
        "unidades": "metros",
        "materiales": [m for m in MATERIALES if m["id"] in usados],
        "plantas": plantas,
        "niveles": niveles,
        "sueltas": sueltas,
        "supuestos": supuestos,
        "caja": {"x0": _r(min(0.0, dx + en[0])), "y0": _r(min(0.0, dy + en[1])),
                 "x1": _r(max(dx + en[2], p.subterraneo.envolvente[2] if p.subterraneo else 0)),
                 "y1": _r(max(dy + en[3], p.subterraneo.envolvente[3] if p.subterraneo else 0)),
                 "z0": _r(niveles[0]["npt"]), "z1": _r(techo + e)},
        "avisos": list(p.avisos),
        "entorno": entorno_de(proyecto),
    }


# --------------------------------------------------------------------------- terreno y entorno

def terreno_de(proyecto: Proyecto) -> dict[str, Any] | None:
    """El terreno como rectángulo: el paquete no trae su plano, solo la superficie y el perímetro (hoja «Parámetros»).
    Con esos dos números el rectángulo es único. El edificio se centra en él. Es un supuesto y se declara."""
    import math

    a = (proyecto.parametros.get("a_terreno") or {}).get("valor")
    per = (proyecto.parametros.get("p_terreno") or {}).get("valor")
    if not a or not per:
        return None
    s = per / 2
    disc = s * s - 4 * a
    if disc < 0:
        return None
    largo, corto = (s + math.sqrt(disc)) / 2, (s - math.sqrt(disc)) / 2
    x0, y0, x1, y1 = _caja_planta(proyecto.planos)
    bx, by = x1 - x0, y1 - y0
    ancho, fondo = (largo, corto) if bx >= by else (corto, largo)
    if bx > ancho or by > fondo:
        ancho, fondo = fondo, ancho
    cabe = bx <= ancho + 1e-6 and by <= fondo + 1e-6
    return {"ancho": _r(ancho, 2), "fondo": _r(fondo, 2), "x0": _r((x0 + x1) / 2 - ancho / 2, 2),
            "y0": _r((y0 + y1) / 2 - fondo / 2, 2), "cabe": cabe}


def _caja_planta(p: Planos) -> tuple[float, float, float, float]:
    dx, dy = (p.subterraneo.proyeccion_torre[:2] if p.subterraneo and p.subterraneo.proyeccion_torre else (0.0, 0.0))
    en = p.envolvente
    se = p.subterraneo.envolvente if p.subterraneo else None
    return (min(0.0, dx + en[0]), min(0.0, dy + en[1]), max(dx + en[2], se[2] if se else 0), max(dy + en[3], se[3] if se else 0))


def _anillos(geom: dict[str, Any]) -> list[list[list[float]]]:
    t, c = geom["type"], geom["coordinates"]
    if t == "Polygon":
        return [c[0]]
    if t == "MultiPolygon":
        return [pol[0] for pol in c]
    if t == "LineString":
        return [c]
    if t == "MultiLineString":
        return list(c)
    return []


def entorno_de(proyecto: Proyecto) -> dict[str, Any] | None:
    """El terreno y, si está descargado (`contexto.json`, ver scripts/descargar_contexto_proyecto.py), su entorno de
    OpenStreetMap en las coordenadas del modelo: calles, edificios vecinos con su altura, áreas verdes y agua."""
    import json

    t = terreno_de(proyecto)
    if t is None:
        return None
    x0, y0 = t["x0"], t["y0"]
    e: dict[str, Any] = {
        "terreno": {"puntos": [[x0, y0], [_r(x0 + t["ancho"], 2), y0], [_r(x0 + t["ancho"], 2), _r(y0 + t["fondo"], 2)],
                               [x0, _r(y0 + t["fondo"], 2)]], "ancho": t["ancho"], "fondo": t["fondo"]},
        "calles": [], "edificios": [], "verdes": [], "agua": [], "ilustrativa": True, "calle_frente": None,
        "nota": "Terreno rectangular supuesto: sale de la superficie y el perímetro del presupuesto, no de un plano.",
        "licencia": None,
    }
    ruta = proyecto.carpeta / "contexto.json"
    if not ruta.exists():
        return e
    ctx = json.loads(ruta.read_text(encoding="utf-8"))
    for f in ctx["features"]:
        pr = f["properties"]
        for anillo in _anillos(f["geometry"]):
            pts = [[_r(x + x0, 2), _r(y + y0, 2)] for x, y in anillo]
            if pr["tipo"] == "calle":
                e["calles"].append({"puntos": pts, "nombre": pr.get("nombre"), "ancho": pr.get("ancho_m") or 6.0,
                                    "clase": pr.get("highway")})
            elif pr["tipo"] == "edificio":
                e["edificios"].append({"puntos": pts[:-1] if pts[0] == pts[-1] else pts, "alto": pr.get("altura_m") or 3.0,
                                       "alto_supuesto": bool(pr.get("altura_supuesta")), "nombre": pr.get("nombre")})
            elif pr["tipo"] in ("verde", "agua") and len(pts) >= 4:
                e["verdes" if pr["tipo"] == "verde" else "agua"].append({"puntos": pts[:-1] if pts[0] == pts[-1] else pts})
    e.update(calle_frente=ctx.get("calle_frente"), licencia=ctx.get("licencia"), origen=ctx.get("origen"),
             radio=ctx.get("radio_m"), nota=e["nota"] + " " + " ".join(ctx.get("notas", [])))
    return e


def piezas_absolutas(modelo: dict[str, Any]):
    """Recorre todas las piezas del edificio en coordenadas del proyecto: (pieza desplazada, id del nivel)."""
    for n in modelo["niveles"]:
        for pz in [n["losa"], *modelo["plantas"][n["planta"]]]:
            q = dict(pz)
            if pz["forma"] == "prisma":
                q["puntos"] = _mover(pz["puntos"], n["dx"], n["dy"])
                q["z0"], q["z1"] = _r(pz["z0"] + n["npt"]), _r(pz["z1"] + n["npt"])
            elif pz["forma"] == "tubo":
                q["puntos"] = [[_r(x + n["dx"]), _r(y + n["dy"]), _r(z + n["npt"])] for x, y, z in pz["puntos"]]
            else:
                q["centro"] = [_r(pz["centro"][0] + n["dx"]), _r(pz["centro"][1] + n["dy"])]
                q["z0"], q["z1"] = _r(pz["z0"] + n["npt"]), _r(pz["z1"] + n["npt"])
            yield q, n["id"]
    for pz in modelo["sueltas"]:
        yield pz, None


# --------------------------------------------------------------------------- cubicación

def cubicar(modelo: dict[str, Any]) -> list[dict[str, Any]]:
    """Cantidad de cada material en todo el edificio y nivel por nivel (sin las piezas esquemáticas)."""
    total: dict[str, float] = {}
    por_nivel: dict[str, dict[str, float]] = {}
    piezas: dict[str, int] = {}
    for n in modelo["niveles"]:
        for pz in [n["losa"], *modelo["plantas"][n["planta"]]]:
            if pz.get("esquematico"):
                continue
            total[pz["material"]] = total.get(pz["material"], 0.0) + pz["cant"]
            por_nivel.setdefault(pz["material"], {})[n["id"]] = por_nivel.get(pz["material"], {}).get(n["id"], 0.0) + pz["cant"]
            piezas[pz["material"]] = piezas.get(pz["material"], 0) + 1
    for pz in modelo["sueltas"]:
        if pz.get("esquematico"):
            continue
        total[pz["material"]] = total.get(pz["material"], 0.0) + pz["cant"]
        por_nivel.setdefault(pz["material"], {})["cubierta"] = por_nivel.get(pz["material"], {}).get("cubierta", 0.0) + pz["cant"]
        piezas[pz["material"]] = piezas.get(pz["material"], 0) + 1
    filas = []
    for m in modelo["materiales"]:
        if m["id"] not in total:
            continue
        filas.append({"material": m["id"], "nombre": m["nombre"], "grupo": m["grupo"], "unidad": m["unidad"],
                      "unidad_txt": UNIDAD_TXT[m["unidad"]], "cantidad": _r(total[m["id"]], 2), "piezas": piezas[m["id"]],
                      "color": m["color"], "capa": m["capa"],
                      "por_nivel": {k: _r(v, 2) for k, v in por_nivel[m["id"]].items()}})
    return filas


# --------------------------------------------------------------------------- contra el presupuesto

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def evaluar_criterio(criterio: str, valores: dict[str, float]) -> float:
    """Evalúa un criterio de cubicación del presupuesto («fach*e_ext*h_piso*pisos*f_vanos»): solo números,
    nombres de parámetros, + − × ÷ y paréntesis. Cualquier otra cosa es `ValueError`."""

    def ev(n: ast.AST) -> float:
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return float(n.value)
        if isinstance(n, ast.Name):
            if n.id not in valores:
                raise ValueError(f"El criterio usa «{n.id}», que no está en los parámetros.")
            return float(valores[n.id])
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            return -ev(n.operand) if isinstance(n.op, ast.USub) else ev(n.operand)
        raise ValueError(f"No sé leer el criterio «{criterio}».")

    try:
        return ev(ast.parse(str(criterio), mode="eval"))
    except SyntaxError as err:
        raise ValueError(f"No sé leer el criterio «{criterio}».") from err


def _nombres(criterio: str) -> list[str]:
    try:
        return sorted({n.id for n in ast.walk(ast.parse(str(criterio), mode="eval")) if isinstance(n, ast.Name)})
    except SyntaxError:
        return []


def _estado(plano: float, ppto: float, entero: bool) -> str:
    if entero:
        return "coincide" if round(plano) == round(ppto) else "difiere"
    base = max(abs(ppto), 1e-9)
    d = abs(plano - ppto) / base
    return "coincide" if d <= 0.005 else "revisar" if d <= 0.05 else "difiere"


def comparar(proyecto: Proyecto, modelo: dict[str, Any] | None = None) -> dict[str, Any]:
    """Los planos contra el presupuesto: parámetros, partidas recalculadas y materiales valorizados."""
    modelo = modelo or construir(proyecto)
    med = medidas(proyecto.planos)
    par = proyecto.parametros
    filas_par = []
    for cod, info in par.items():
        if cod not in med:
            continue
        plano, ppto = med[cod]["valor"], info["valor"]
        entero = info.get("unidad") == "un"
        filas_par.append({
            "codigo": cod, "descripcion": info["descripcion"], "unidad": info.get("unidad"),
            "presupuesto": ppto, "plano": plano, "diferencia": _r(plano - ppto, 3),
            "diferencia_pct": _r((plano - ppto) / ppto * 100, 1) if ppto else None,
            "estado": _estado(plano, ppto, entero), "como_se_midio": med[cod]["como"],
            "fuente_presupuesto": info.get("fuente"),
        })
    distintos = {f["codigo"] for f in filas_par if f["estado"] != "coincide"}
    v_ppto = {k: v["valor"] for k, v in par.items()}
    v_plano = {**v_ppto, **{f["codigo"]: f["plano"] for f in filas_par}}

    filas_part, delta_total = [], 0.0
    for pt in proyecto.partidas:
        usa = [n for n in _nombres(pt.get("criterio") or "") if n in distintos]
        if not usa or pt.get("pu_uf") is None or pt.get("cantidad") is None:
            continue
        try:
            q0 = evaluar_criterio(pt["criterio"], v_ppto)
            q1 = evaluar_criterio(pt["criterio"], v_plano)
        except ValueError:
            continue
        if abs(q0 - pt["cantidad"]) > 0.005 * max(abs(pt["cantidad"]), 1.0):
            continue  # el criterio escrito no reproduce la cantidad del presupuesto: no se recalcula
        delta = (q1 - q0) * pt["pu_uf"]
        delta_total += delta
        filas_part.append({
            "item": pt["item"], "descripcion": pt["descripcion"], "unidad": pt["unidad"], "criterio": pt["criterio"],
            "cambia_por": usa, "cantidad_presupuesto": _r(q0, 2), "cantidad_plano": _r(q1, 2), "pu_uf": pt["pu_uf"],
            "total_presupuesto_uf": _r(q0 * pt["pu_uf"], 1), "total_plano_uf": _r(q1 * pt["pu_uf"], 1),
            "diferencia_uf": _r(delta, 1),
        })
    filas_part.sort(key=lambda f: abs(f["diferencia_uf"]), reverse=True)

    cd = proyecto.totales.get("COSTO DIRECTO")
    factor = (1 + v_ppto.get("gg", 0) + v_ppto.get("util", 0)) * (1 + v_ppto.get("iva", 0))
    resumen: dict[str, Any] = {
        "parametros_medidos": len(filas_par), "parametros_coinciden": sum(1 for f in filas_par if f["estado"] == "coincide"),
        "parametros_por_revisar": [f["codigo"] for f in filas_par if f["estado"] != "coincide"],
        "partidas_recalculadas": len(filas_part),
        "costo_directo_presupuesto_uf": _r(cd, 1) if cd else None,
        "diferencia_costo_directo_uf": _r(delta_total, 1),
        "diferencia_con_gg_utilidad_e_iva_uf": _r(delta_total * factor, 1),
        "diferencia_pct": _r(delta_total / cd * 100, 2) if cd else None,
    }
    resumen["frase"] = _frase(resumen, filas_par)

    por_item = {pt["item"]: pt for pt in proyecto.partidas}
    materiales = []
    for fila in cubicar(modelo):
        mat = MATERIAL[fila["material"]]
        pts = [por_item[i] for i in mat["partidas"] if i in por_item and por_item[i]["unidad"] == mat["unidad"]]
        f = {k: fila[k] for k in ("material", "nombre", "grupo", "unidad", "unidad_txt", "cantidad", "color")}
        if pts and sum(x["cantidad"] or 0 for x in pts) > 0:
            q = sum(x["cantidad"] for x in pts)
            total = sum(x["total_uf"] for x in pts)
            pu = total / q
            f.update({"partidas": [x["item"] for x in pts], "pu_uf": _r(pu, 4), "valor_modelo_uf": _r(fila["cantidad"] * pu, 1),
                      "cantidad_presupuesto": _r(q, 2), "total_presupuesto_uf": _r(total, 1),
                      "diferencia_pct": _r((fila["cantidad"] - q) / q * 100, 1)})
        else:
            f.update({"partidas": [], "pu_uf": None, "valor_modelo_uf": None, "cantidad_presupuesto": None,
                      "total_presupuesto_uf": None, "diferencia_pct": None})
        materiales.append(f)
    return {"proyecto": proyecto.ficha(), "resumen": resumen, "parametros": filas_par, "partidas": filas_part,
            "materiales": materiales,
            "nota_materiales": ("Las cantidades de materiales salen de la geometría del modelo 3D: muros entre losas, con los vanos "
                                "de puertas y ventanas descontados uno por uno. El presupuesto cubica con largos por altura de piso "
                                "y un factor de vanos, así que no tienen por qué coincidir; la comparación limpia es la de partidas."),
            "ficticio": True}


def _minuscula(s: str) -> str:
    return s[:1].lower() + s[1:]


def _frase(r: dict[str, Any], filas: list[dict[str, Any]]) -> str:
    n, ok = r["parametros_medidos"], r["parametros_coinciden"]
    if n == ok:
        return f"Los planos confirman los {n} parámetros de cubicación que se pueden medir en ellos."
    dif = [f for f in filas if f["estado"] != "coincide"]
    partes = [f"{_minuscula(f['descripcion'].split('(')[0].strip())}: el presupuesto usa {num_es(f['presupuesto'], 2)} "
              f"y el plano mide {num_es(f['plano'], 2)} {UNIDAD_TXT.get(f['unidad'], f['unidad'] or '')}".strip() for f in dif]
    d = r["diferencia_costo_directo_uf"]
    sentido = "baja" if d < 0 else "sube"
    return (f"Los planos confirman {ok} de los {n} parámetros de cubicación. No coinciden: {'; '.join(partes)}. "
            f"Recalculando las {r['partidas_recalculadas']} partidas que dependen de ellos con el criterio del propio presupuesto, "
            f"el costo directo {sentido} {num_es(abs(d), 1)} UF ({num_es(abs(r['diferencia_pct'] or 0), 2)} %).")
