"""Carga de datos. Es el ÚNICO módulo que lee `cad/data/` (o el directorio en `NEXTBRICK_CAD_DATA`).

Lee la forma real de cada archivo con claves por nombre (ESQUEMAS.md y los JSON de `normativa/`).
- Clave extra que no conoce: se ignora (queda en `crudo`).
- Clave opcional que falta o viene en `null`: queda `None` («sin dato»).
- Clave obligatoria que falta, o un valor con una forma que no entiende: `ErrorDatos`, que dice
  archivo y ruta. No adivina: si cambia la forma de un archivo, hay que cambiar este módulo.
"""

from __future__ import annotations

import json
import os
import re
from functools import cached_property
from pathlib import Path
from typing import Any

from shapely.geometry import Point, shape

from .formato import normalizar, normalizar_region, normalizar_zona
from .modelos import (
    Aprobacion, BandaUnidades, ComunaSismica, ComunaTermica, CondicionRegimen, Fuente, Handoff, Lote,
    Normativa, Precio, Regimen629, Regla, ReglaAdosamiento, Sanitario, TramoDistanciamiento, Vit, Zona,
)

ENV_DATOS = "NEXTBRICK_CAD_DATA"
ENV_HANDOFF = "NEXTBRICK_CAD_HANDOFF"
ENV_HANDOFF_URL = "NEXTBRICK_CAD_HANDOFF_URL"  # GET …/api/estudio/licitaciones/{id}/contexto-cad?preset=…
ENV_HANDOFF_ESTUDIO = "NEXTBRICK_CAD_HANDOFF_ESTUDIO"  # "0" apaga la llamada en el mismo proceso
ENV_LICITACION = "NEXTBRICK_CAD_LICITACION"
ENV_PRESET = "NEXTBRICK_CAD_PRESET"
PRESET_POR_OMISION = "equilibrado"

# OGUC art. 1.1.2, def. «Densidad bruta»: la franja de espacio público que se suma al predio llega
# hasta el eje de la calle, con un ancho máximo de 30 m. oguc.json lo dice en prosa
# (`densidad.superficie_bruta_incluye`); si algún día trae `densidad.franja_bruta_max_m`, manda ese.
FRANJA_BRUTA_MAX_M_OGUC = 30.0


class ErrorDatos(ValueError):
    """Un archivo de datos no tiene la forma que el motor sabe leer."""


def directorio_datos(raiz: str | Path | None = None) -> Path:
    """Directorio de datos: argumento, o `$NEXTBRICK_CAD_DATA`, o `cad/data` junto al paquete."""
    if raiz:
        return Path(raiz).expanduser().resolve()
    env = os.environ.get(ENV_DATOS)
    if env:
        return Path(env).expanduser().resolve()
    return Path(__file__).resolve().parents[2] / "data"


# --------------------------------------------------------------------------- lectura estricta


def _leer_json(ruta: Path) -> Any:
    """JSON del archivo, o None si no existe. Un JSON roto es un error, no un «sin dato»."""
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return None
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise ErrorDatos(f"{ruta}: no es un JSON válido ({e})") from e


def _dict(v: Any, donde: str, *, opcional: bool = False) -> dict[str, Any] | None:
    if v is None and opcional:
        return None
    if not isinstance(v, dict):
        raise ErrorDatos(f"{donde}: se esperaba un objeto y vino {type(v).__name__}")
    return v


def _lista(v: Any, donde: str, *, opcional: bool = False) -> list[Any] | None:
    if v is None and opcional:
        return None
    if not isinstance(v, list):
        raise ErrorDatos(f"{donde}: se esperaba una lista y vino {type(v).__name__}")
    return v


def _req(d: dict[str, Any], clave: str, donde: str) -> Any:
    if clave not in d:
        raise ErrorDatos(f"{donde}: falta la clave «{clave}»")
    return d[clave]


def _num(v: Any, donde: str, *, opcional: bool = True) -> float | None:
    if v is None:
        if opcional:
            return None
        raise ErrorDatos(f"{donde}: falta el número")
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ErrorDatos(f"{donde}: se esperaba un número y vino {v!r}")
    return float(v)


def _ent(v: Any, donde: str, *, opcional: bool = True) -> int | None:
    f = _num(v, donde, opcional=opcional)
    if f is None:
        return None
    if abs(f - round(f)) > 1e-9:
        raise ErrorDatos(f"{donde}: se esperaba un entero y vino {v!r}")
    return int(round(f))


def _txt(v: Any, donde: str, *, opcional: bool = True) -> str | None:
    if v is None:
        if opcional:
            return None
        raise ErrorDatos(f"{donde}: falta el texto")
    if not isinstance(v, str):
        raise ErrorDatos(f"{donde}: se esperaba un texto y vino {v!r}")
    return v


def _bool(v: Any, donde: str) -> bool | None:
    if v is None or isinstance(v, bool):
        return v
    raise ErrorDatos(f"{donde}: se esperaba true/false/null y vino {v!r}")


def _lista_txt(v: Any, donde: str) -> list[str] | None:
    lst = _lista(v, donde, opcional=True)
    if lst is None:
        return None
    return [_txt(x, f"{donde}[{i}]", opcional=False) for i, x in enumerate(lst)]  # type: ignore[misc]


def _fuente(v: Any, donde: str) -> Fuente | None:
    """`{"texto", "url"}`, un texto, o una lista de esos (se unen en una cita compuesta)."""
    if v is None:
        return None
    if isinstance(v, str):
        return Fuente(v, v if v.startswith("http") else None)
    if isinstance(v, dict):
        texto, url = _txt(v.get("texto"), f"{donde}.texto"), _txt(v.get("url"), f"{donde}.url")
        return Fuente(texto, url) if (texto or url) else None
    if isinstance(v, list):
        fs = [f for f in (_fuente(x, f"{donde}[{i}]") for i, x in enumerate(v)) if f]
        out = fs[0] if fs else None
        for f in fs[1:]:
            out = out.unir(f)  # type: ignore[union-attr]
        return out
    raise ErrorDatos(f"{donde}: fuente con forma desconocida {v!r}")


def _puntos(v: Any, donde: str) -> list[tuple[float, float]]:
    lst = _lista(v, donde)
    pts = []
    for i, p in enumerate(lst):  # type: ignore[arg-type]
        if not isinstance(p, (list, tuple)) or len(p) != 2:
            raise ErrorDatos(f"{donde}[{i}]: se esperaba [x, y] y vino {p!r}")
        pts.append((_num(p[0], f"{donde}[{i}][0]", opcional=False), _num(p[1], f"{donde}[{i}][1]", opcional=False)))
    if len(pts) > 3 and pts[0] == pts[-1]:
        pts = pts[:-1]
    if len(pts) < 3:
        raise ErrorDatos(f"{donde}: un polígono necesita al menos 3 vértices")
    return pts  # type: ignore[return-value]


def _area_firmada(pts: list[tuple[float, float]]) -> float:
    a = 0.0
    for i, (x0, y0) in enumerate(pts):
        x1, y1 = pts[(i + 1) % len(pts)]
        a += x0 * y1 - x1 * y0
    return a / 2


def _ccw(pts: list[tuple[float, float]], arista: int) -> tuple[list[tuple[float, float]], int, bool]:
    """Orienta antihorario. Si invierte, devuelve el índice de la misma arista en el nuevo orden."""
    if _area_firmada(pts) >= 0:
        return pts, arista, False
    n = len(pts)
    return pts[::-1], (n - 2 - arista) % n, True


def _region(v: Any, donde: str) -> str | None:
    t = _txt(v, donde)
    if t is None:
        return None
    r = normalizar_region(t)
    if r is None:
        raise ErrorDatos(f"{donde}: código de región desconocido {v!r}")
    return r


_LETRAS_TERMICAS = "ABCDEFGHI"
_LETRAS_SUELO = "ABCDEF"


def _letra(v: Any, donde: str, validas: str) -> str:
    t = _txt(v, donde, opcional=False).strip().upper()  # type: ignore[union-attr]
    if t not in validas or len(t) != 1:
        raise ErrorDatos(f"{donde}: se esperaba una letra de {validas} y vino {v!r}")
    return t


# --------------------------------------------------------------------------- VIT


def vit_desde_dict(d: dict[str, Any], donde: str = "vit") -> Vit:
    d = _dict(d, donde)  # type: ignore[assignment]
    vid = _txt(_req(d, "id", donde), f"{donde}.id", opcional=False)
    donde = f"{donde} «{vid}»"
    obs: list[str] = list(_lista_txt(d.get("observaciones"), f"{donde}.observaciones") or [])
    huella = _puntos(_req(d, "huella", donde), f"{donde}.huella")
    n = len(huella)
    frente = _ent(d.get("frente_arista"), f"{donde}.frente_arista") or 0
    if not 0 <= frente < n:
        raise ErrorDatos(f"{donde}.frente_arista: {frente} no es una arista de la huella (0 a {n - 1})")
    vanos: list[bool | None] = [None] * n
    for k, f in enumerate(_lista(d.get("fachadas"), f"{donde}.fachadas", opcional=True) or []):
        w = f"{donde}.fachadas[{k}]"
        f = _dict(f, w)
        i = _ent(_req(f, "arista", w), f"{w}.arista", opcional=False)
        if not 0 <= i < n:  # type: ignore[operator]
            raise ErrorDatos(f"{w}.arista: {i} no es una arista de la huella (0 a {n - 1})")
        vanos[i] = _bool(f.get("con_vano"), f"{w}.con_vano")  # type: ignore[index]
    huella_ccw, frente_ccw, invertida = _ccw(huella, frente)
    if invertida:
        vanos = [vanos[(n - 2 - j) % n] for j in range(n)]  # al invertir, la arista i pasa a ser la n-2-i
        obs.append("La huella venía en sentido horario; se invirtió a antihorario.")
    pisos = _ent(d.get("pisos"), f"{donde}.pisos")
    altura_piso = _num(d.get("altura_piso_m"), f"{donde}.altura_piso_m")
    altura = _num(d.get("altura_total_m"), f"{donde}.altura_total_m")
    if altura is None and pisos and altura_piso:
        altura = pisos * altura_piso
        obs.append("Altura total estimada como pisos × altura de piso.")
    ap = _dict(d.get("aprobacion"), f"{donde}.aprobacion", opcional=True) or {}
    w = f"{donde}.aprobacion"
    zs = ap.get("zona_sismica")
    zona_sismica: int | list[int] | None
    if isinstance(zs, list):
        zona_sismica = [_ent(x, f"{w}.zona_sismica[{i}]", opcional=False) for i, x in enumerate(zs)]  # type: ignore[misc]
    else:
        zona_sismica = _ent(zs, f"{w}.zona_sismica")
    su = ap.get("suelo_tipo")
    suelo: str | list[str] | None
    if isinstance(su, list):
        suelo = [_letra(x, f"{w}.suelo_tipo[{i}]", _LETRAS_SUELO) for i, x in enumerate(su)]
    else:
        suelo = None if su is None else _letra(su, f"{w}.suelo_tipo", _LETRAS_SUELO)
    termicas = _lista(ap.get("zonas_termicas"), f"{w}.zonas_termicas", opcional=True)
    cobertura = _lista(ap.get("cobertura_regiones"), f"{w}.cobertura_regiones", opcional=True)
    aprob = Aprobacion(
        zonas_termicas=[_letra(x, f"{w}.zonas_termicas[{i}]", _LETRAS_TERMICAS) for i, x in enumerate(termicas)] if termicas is not None else None,
        zona_sismica=zona_sismica,
        suelo_tipo=suelo,
        cobertura_regiones=[_region(x, f"{w}.cobertura_regiones[{i}]") for i, x in enumerate(cobertura)] if cobertura is not None else None,  # type: ignore[misc]
        fundacion_tipo=_txt(ap.get("fundacion_tipo"), f"{w}.fundacion_tipo"),
        pisos_max=_ent(ap.get("pisos_max"), f"{w}.pisos_max"),
    )
    fuentes = [f for f in (_fuente(x, f"{donde}.fuentes[{i}]") for i, x in
                           enumerate(_lista(d.get("fuentes"), f"{donde}.fuentes", opcional=True) or [])) if f]
    return Vit(
        id=vid, nombre=_txt(d.get("nombre"), f"{donde}.nombre"), huella=huella_ccw, con_vano=vanos,  # type: ignore[arg-type]
        frente_arista=frente_ccw % n, pisos=pisos, altura_piso_m=altura_piso, altura_total_m=altura,
        unidades=_ent(d.get("unidades"), f"{donde}.unidades"),
        sup_edificada_total_m2=_num(d.get("sup_edificada_total_m2"), f"{donde}.sup_edificada_total_m2"),
        habitantes_por_unidad=_num(d.get("habitantes_por_unidad"), f"{donde}.habitantes_por_unidad"),
        aprobacion=aprob, fabricante=_txt(d.get("fabricante"), f"{donde}.fabricante"),
        programa=_txt(d.get("programa"), f"{donde}.programa"),
        codigo_aprobacion=_txt(d.get("codigo_aprobacion"), f"{donde}.codigo_aprobacion"),
        sup_unidad_m2=_num(d.get("sup_unidad_m2"), f"{donde}.sup_unidad_m2"),
        sistema_constructivo=_txt(d.get("sistema_constructivo"), f"{donde}.sistema_constructivo"),
        fuentes=fuentes, observaciones=obs, ficticio=bool(_bool(d.get("ficticio"), f"{donde}.ficticio")),
        nota_ficticio=_txt(d.get("nota_ficticio"), f"{donde}.nota_ficticio"), crudo=d,
    )


# --------------------------------------------------------------------------- Lote


def lote_desde_dict(d: dict[str, Any], donde: str = "lote") -> Lote:
    d = _dict(d, donde)  # type: ignore[assignment]
    lid = _txt(_req(d, "id", donde), f"{donde}.id", opcional=False)
    donde = f"{donde} «{lid}»"
    obs: list[str] = list(_lista_txt(d.get("observaciones"), f"{donde}.observaciones") or [])
    pol = _puntos(_req(d, "poligono", donde), f"{donde}.poligono")
    frente = _ent(d.get("frente_arista"), f"{donde}.frente_arista") or 0
    if not 0 <= frente < len(pol):
        raise ErrorDatos(f"{donde}.frente_arista: {frente} no es una arista del polígono (0 a {len(pol) - 1})")
    n_pts = len(pol)
    frentes_raw = _lista(d.get("frentes_aristas"), f"{donde}.frentes_aristas", opcional=True) or []
    frentes: list[tuple[int, float | None]] = []
    for i, fr in enumerate(frentes_raw):
        w = f"{donde}.frentes_aristas[{i}]"
        if isinstance(fr, dict):
            k = _ent(_req(fr, "arista", w), f"{w}.arista", opcional=False)
            anc = _num(fr.get("ancho_calle_m"), f"{w}.ancho_calle_m")
        else:
            k, anc = _ent(fr, w, opcional=False), None
        if not 0 <= k < n_pts:  # type: ignore[operator]
            raise ErrorDatos(f"{w}: {k} no es una arista del polígono (0 a {n_pts - 1})")
        frentes.append((k, anc))  # type: ignore[arg-type]
    pol, frente, inv = _ccw(pol, frente)
    if inv:
        obs.append("El polígono venía en sentido horario; se invirtió a antihorario.")
        frentes = [((n_pts - 2 - k) % n_pts, anc) for k, anc in frentes]
    frente = frente % n_pts
    if frentes and frente not in {k for k, _ in frentes}:
        frentes.insert(0, (frente, None))
    esquina = bool(_bool(d.get("esquina"), f"{donde}.esquina")) or len(frentes) > 1
    if esquina and len(frentes) < 2:
        obs.append("Lote esquina sin «frentes_aristas»: el motor revisa un solo frente y trata la otra calle como un "
                   "vecino. El antejardín y la rasante de la segunda calle no se revisan: el resultado no vale para "
                   "este lote esquina.")
    centro = _dict(d.get("centro"), f"{donde}.centro", opcional=True)
    lonlat = None
    if centro is not None:
        lonlat = (_num(_req(centro, "lon", f"{donde}.centro"), f"{donde}.centro.lon", opcional=False),
                  _num(_req(centro, "lat", f"{donde}.centro"), f"{donde}.centro.lat", opcional=False))
    suelo = _dict(d.get("suelo"), f"{donde}.suelo", opcional=True) or {}
    tipo = suelo.get("tipo")
    san = _dict(d.get("sanitario"), f"{donde}.sanitario", opcional=True) or {}
    w = f"{donde}.sanitario"
    return Lote(
        id=lid, nombre=_txt(d.get("nombre"), f"{donde}.nombre"), poligono=pol, frente_arista=frente % len(pol),  # type: ignore[arg-type]
        comuna=_txt(d.get("comuna"), f"{donde}.comuna"), region_codigo=_region(d.get("region_codigo"), f"{donde}.region_codigo"),
        zona=_txt(d.get("zona"), f"{donde}.zona"), centro=lonlat,  # type: ignore[arg-type]
        ancho_calle_m=_num(d.get("ancho_calle_m"), f"{donde}.ancho_calle_m"),
        suelo_tipo=None if tipo is None else _letra(tipo, f"{donde}.suelo.tipo", _LETRAS_SUELO),
        suelo_ficticio=bool(_bool(suelo.get("ficticio"), f"{donde}.suelo.ficticio")),
        sanitario=Sanitario(
            agua_potable_red=_bool(san.get("agua_potable_red"), f"{w}.agua_potable_red"),
            alcantarillado_red=_bool(san.get("alcantarillado_red"), f"{w}.alcantarillado_red"),
            distancia_red_m=_num(san.get("distancia_red_m"), f"{w}.distancia_red_m"),
            ficticio=bool(_bool(san.get("ficticio"), f"{w}.ficticio")),
        ),
        pendiente_pct=_num(d.get("pendiente_pct"), f"{donde}.pendiente_pct"),
        altitud_m=_num(d.get("altitud_m"), f"{donde}.altitud_m"),
        frentes_aristas=tuple(k for k, _ in frentes) if len(frentes) > 1 else (),
        anchos_calle={k: anc for k, anc in frentes if anc is not None} if len(frentes) > 1 else {},
        esquina=esquina,
        ficticio=bool(_bool(d.get("ficticio"), f"{donde}.ficticio")),
        nota_ficticio=_txt(d.get("nota_ficticio"), f"{donde}.nota_ficticio"), observaciones=obs, crudo=d,
    )


# --------------------------------------------------------------------------- Contexto (OSM, solo dibujo)


def contexto_desde_dict(d: Any, donde: str = "contexto", lote_id: str | None = None):
    """`data/contexto/<lote>.json` → `Contexto` (geometrías en metros del lote). Ver ESQUEMAS.md."""
    from .contexto import AreaCtx, CalleCtx, Contexto, EdificioCtx

    d = _dict(d, donde)
    if _req(d, "type", donde) != "FeatureCollection":  # type: ignore[arg-type]
        raise ErrorDatos(f"{donde}: se esperaba una FeatureCollection")
    lid = _txt(_req(d, "lote", donde), f"{donde}.lote", opcional=False)  # type: ignore[arg-type]
    if lote_id is not None and lid != lote_id:
        raise ErrorDatos(f"{donde}.lote: dice {lid!r} y el archivo es de {lote_id!r}")
    origen = _dict(_req(d, "origen", donde), f"{donde}.origen")  # type: ignore[arg-type]
    for k in ("lon", "lat"):
        _num(_req(origen, k, f"{donde}.origen"), f"{donde}.origen.{k}", opcional=False)  # type: ignore[arg-type]
    _num(origen.get("rotacion_grados"), f"{donde}.origen.rotacion_grados")  # type: ignore[union-attr]
    calles, edificios, agua, verde = [], [], [], []
    for k, f in enumerate(_lista(_req(d, "features", donde), f"{donde}.features")):  # type: ignore[arg-type]
        w = f"{donde}.features[{k}]"
        f = _dict(f, w)
        p = _dict(_req(f, "properties", w), f"{w}.properties")  # type: ignore[arg-type]
        try:
            g = shape(_dict(_req(f, "geometry", w), f"{w}.geometry"))  # type: ignore[arg-type]
        except (ValueError, TypeError, AttributeError) as e:
            raise ErrorDatos(f"{w}.geometry: geometría que no se puede leer ({e})") from e
        if g.is_empty:
            continue
        tipo = _txt(_req(p, "tipo", f"{w}.properties"), f"{w}.properties.tipo", opcional=False)  # type: ignore[arg-type]
        nombre = _txt(p.get("nombre"), f"{w}.properties.nombre")  # type: ignore[union-attr]
        osm = _txt(p.get("osm"), f"{w}.properties.osm")  # type: ignore[union-attr]
        if tipo == "calle":
            calles.append(CalleCtx(g, nombre, _txt(p.get("highway"), f"{w}.properties.highway") or "road",  # type: ignore[union-attr]
                                   _num(_req(p, "ancho_m", f"{w}.properties"), f"{w}.properties.ancho_m", opcional=False),  # type: ignore[arg-type]
                                   bool(_bool(p.get("ancho_supuesto"), f"{w}.properties.ancho_supuesto")), osm))  # type: ignore[union-attr]
        elif tipo == "edificio":
            edificios.append(EdificioCtx(
                g, _num(_req(p, "altura_m", f"{w}.properties"), f"{w}.properties.altura_m", opcional=False),  # type: ignore[arg-type]
                bool(_bool(p.get("altura_supuesta"), f"{w}.properties.altura_supuesta")),  # type: ignore[union-attr]
                _ent(p.get("niveles"), f"{w}.properties.niveles"), nombre, osm))  # type: ignore[union-attr]
        elif tipo in ("agua", "verde"):
            (agua if tipo == "agua" else verde).append(
                AreaCtx(g, tipo, _txt(p.get("clase"), f"{w}.properties.clase"), nombre, osm))  # type: ignore[union-attr]
        else:
            raise ErrorDatos(f"{w}.properties.tipo: tipo desconocido {tipo!r} (calle, edificio, agua o verde)")
    fuente = _dict(d.get("fuente"), f"{donde}.fuente", opcional=True) or {}
    return Contexto(
        lote_id=lid, calles=tuple(calles), edificios=tuple(edificios), agua=tuple(agua), verde=tuple(verde),  # type: ignore[arg-type]
        ubicacion_ilustrativa=bool(_bool(d.get("ubicacion_ilustrativa"), f"{donde}.ubicacion_ilustrativa")),
        origen={"lon": origen["lon"], "lat": origen["lat"], "rotacion_grados": origen.get("rotacion_grados") or 0.0},  # type: ignore[index,union-attr]
        descargado=_txt(d.get("descargado"), f"{donde}.descargado"),
        fuente={"texto": fuente.get("texto"), "url": fuente.get("url")},
        licencia=_txt(d.get("licencia"), f"{donde}.licencia") or "© colaboradores de OpenStreetMap (ODbL)",
        notas=tuple(_lista_txt(d.get("notas"), f"{donde}.notas") or []),
    )


# --------------------------------------------------------------------------- Zona


def _regla(v: Any, donde: str, unidad: str) -> Regla | None:
    """`null`, `{"tipo": "oguc"}` o `{"tipo": "valor", "metros"|"grados": n}` (ver zonas/LEEME.md)."""
    if v is None:
        return None
    v = _dict(v, donde)
    tipo = _req(v, "tipo", donde)  # type: ignore[arg-type]
    if tipo == "oguc":
        return Regla("oguc")
    if tipo == "valor":
        n = _num(_req(v, unidad, donde), f"{donde}.{unidad}", opcional=False)  # type: ignore[arg-type]
        return Regla("valor", metros=n) if unidad == "metros" else Regla("valor", grados=n)
    raise ErrorDatos(f"{donde}.tipo: se esperaba «oguc» o «valor» y vino {tipo!r}")


def zona_desde_props(p: dict[str, Any], donde: str = "zona") -> Zona:
    p = _dict(p, donde)  # type: ignore[assignment]
    zona = _txt(_req(p, "zona", donde), f"{donde}.zona", opcional=False)
    donde = f"{donde} «{p.get('comuna')} {zona}»"
    agr = p.get("agrupamiento")
    if isinstance(agr, list):
        agr = ", ".join(_txt(x, f"{donde}.agrupamiento", opcional=False) for x in agr)  # type: ignore[misc]
    return Zona(
        comuna=_txt(p.get("comuna"), f"{donde}.comuna"), zona=zona,
        region_codigo=_region(p.get("region_codigo"), f"{donde}.region_codigo"),
        nombre=_txt(p.get("nombre"), f"{donde}.nombre"),
        usos_permitidos_txt=_txt(p.get("usos_permitidos_txt"), f"{donde}.usos_permitidos_txt"),
        usos_prohibidos_txt=_txt(p.get("usos_prohibidos_txt"), f"{donde}.usos_prohibidos_txt"),
        vivienda_permitida=_bool(p.get("vivienda_permitida"), f"{donde}.vivienda_permitida"),
        sdpm_m2=_num(p.get("sdpm_m2"), f"{donde}.sdpm_m2"), cos=_num(p.get("cos"), f"{donde}.cos"),
        cc=_num(p.get("cc"), f"{donde}.cc"), altura_max_m=_num(p.get("altura_max_m"), f"{donde}.altura_max_m"),
        altura_max_pisos=_num(p.get("altura_max_pisos"), f"{donde}.altura_max_pisos"),
        antejardin_m=_num(p.get("antejardin_m"), f"{donde}.antejardin_m"),
        distanciamiento=_regla(p.get("distanciamiento"), f"{donde}.distanciamiento", "metros"),
        rasante=_regla(p.get("rasante"), f"{donde}.rasante", "grados"),
        agrupamiento=_txt(agr, f"{donde}.agrupamiento"),
        densidad_hab_ha=_num(p.get("densidad_hab_ha"), f"{donde}.densidad_hab_ha"),
        fuente=_fuente(p.get("fuente"), f"{donde}.fuente"),
        observaciones=list(_lista_txt(p.get("observaciones"), f"{donde}.observaciones") or []),
        crudo=_dict(p.get("crudo"), f"{donde}.crudo", opcional=True) or {},
    )


# --------------------------------------------------------------------------- Normativa: oguc.json


def _tramos(sec: dict[str, Any], donde: str) -> list[TramoDistanciamiento]:
    filas = _lista(_req(sec, "tramos", donde), f"{donde}.tramos")
    out = []
    for i, f in enumerate(filas):  # type: ignore[arg-type]
        w = f"{donde}.tramos[{i}]"
        f = _dict(f, w)
        out.append(TramoDistanciamiento(
            desde_m=_num(_req(f, "altura_desde_m", w), f"{w}.altura_desde_m", opcional=False),  # type: ignore[arg-type]
            hasta_m=_num(_req(f, "altura_hasta_m", w), f"{w}.altura_hasta_m"),
            con_vano_m=_num(_req(f, "con_vano_m", w), f"{w}.con_vano_m", opcional=False),  # type: ignore[arg-type]
            sin_vano_m=_num(_req(f, "sin_vano_m", w), f"{w}.sin_vano_m", opcional=False),  # type: ignore[arg-type]
        ))
    if not out:
        raise ErrorDatos(f"{donde}.tramos: la tabla está vacía")
    # la tabla tiene que ser contigua y terminar sin tope: si no, no sabemos leerla
    if out[0].desde_m != 0:
        raise ErrorDatos(f"{donde}.tramos: el primer tramo debe partir en 0 m")
    for a, b in zip(out, out[1:]):
        if a.hasta_m is None or abs(a.hasta_m - b.desde_m) > 1e-9:
            raise ErrorDatos(f"{donde}.tramos: los tramos no son contiguos ({a.hasta_m} → {b.desde_m})")
    if out[-1].hasta_m is not None:
        raise ErrorDatos(f"{donde}.tramos: el último tramo debe ser «sobre X m» (altura_hasta_m null)")
    return out


def _adosamiento_general(sec: dict[str, Any], donde: str) -> ReglaAdosamiento:
    return ReglaAdosamiento(
        pct_max_deslinde=_num(_req(sec, "longitud_max_pct_deslinde", donde), f"{donde}.longitud_max_pct_deslinde", opcional=False),  # type: ignore[arg-type]
        altura_max_m=_num(_req(sec, "altura_max_m", donde), f"{donde}.altura_max_m", opcional=False),
        articulo=_txt(sec.get("articulo"), f"{donde}.articulo"), fuente=_fuente(sec.get("fuente"), f"{donde}.fuente"),
    )


_NUMEROS_ES = {"cuatro": 4, "cinco": 5, "seis": 6, "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12,
               "doscientas veinte": 220, "doscientos veinte": 220}


def _valores_629_mas_de_4(sec: dict[str, Any], entrada: dict[str, Any], donde: str) -> dict[str, Any]:
    """Valores del art. 6.2.9 para más de 4 viviendas. Primero, claves del bloque estructurado
    (`unidades_max_total`, `densidad_neta_max_viv_ha`, `pisos_max_hasta_12_unidades`,
    `patio_min_m2_por_unidades`, `adosamiento_distancia_max_m`); si no están, se leen del texto de la
    entrada 6.2.9 de `excepciones_vivienda_social` (texto literal y resumen); si tampoco, el valor
    fijo del código. `origen_valores` dice de dónde salió cada uno."""
    lit = str(entrada.get("texto_literal") or "")
    resumen = " ".join(str(entrada.get(k) or "") for k in ("aplica_a", "que_relaja", "condiciones"))
    out: dict[str, Any] = {}
    origen: dict[str, str] = {}

    def poner(clave: str, valor: Any, de: str) -> None:
        out[clave] = valor
        origen[clave] = de

    # tope de unidades: «hasta doce unidades en un mismo predio»
    if sec.get("unidades_max_total") is not None:
        poner("unidades_max_total", _ent(sec["unidades_max_total"], f"{donde}.unidades_max_total"), "oguc.json (bloque)")
    elif (mt := re.search(r"hasta (\w+) unidades en un mismo predio", lit)) and mt.group(1) in _NUMEROS_ES:
        poner("unidades_max_total", _NUMEROS_ES[mt.group(1)], "texto literal del art. 6.2.9")
    else:
        poner("unidades_max_total", 12, "fijo en el código")
    # densidad neta: «no exceda las doscientas veinte viviendas por hectárea»
    if sec.get("densidad_neta_max_viv_ha") is not None:
        poner("densidad_neta_max_viv_ha", _num(sec["densidad_neta_max_viv_ha"], f"{donde}.densidad_neta_max_viv_ha"),
              "oguc.json (bloque)")
    elif (mt := re.search(r"no exceda las ([a-záéíóú ]+?) viviendas por hect", lit)) and mt.group(1).strip() in _NUMEROS_ES:
        poner("densidad_neta_max_viv_ha", float(_NUMEROS_ES[mt.group(1).strip()]), "texto literal del art. 6.2.9")
    elif mt := re.search(r"(\d+)\s*viv/ha", resumen):
        poner("densidad_neta_max_viv_ha", float(mt.group(1)), "resumen del art. 6.2.9 en oguc.json")
    else:
        poner("densidad_neta_max_viv_ha", 220.0, "fijo en el código")
    # pisos con 5 a 12 viviendas: «hasta 5 pisos más mansarda para >4 y ≤12» (el literal está cortado)
    if sec.get("pisos_max_hasta_12_unidades") is not None:
        poner("pisos_max_hasta_12_unidades", _ent(sec["pisos_max_hasta_12_unidades"], f"{donde}.pisos_max_hasta_12_unidades"),
              "oguc.json (bloque)")
    elif mt := re.search(r"hasta (\d+) pisos más mansarda para >\s*4", resumen):
        poner("pisos_max_hasta_12_unidades", int(mt.group(1)), "resumen del art. 6.2.9 en oguc.json")
    else:
        poner("pisos_max_hasta_12_unidades", 5, "fijo en el código")
    # patio por tramo: «36 m2 para hasta 4 viviendas (60 m2 para 5 a 8, 90 m2 para 9 a 12)»
    if sec.get("patio_min_m2_por_unidades") is not None:
        filas = []
        for i, f in enumerate(_lista(sec["patio_min_m2_por_unidades"], f"{donde}.patio_min_m2_por_unidades")):  # type: ignore[arg-type]
            w = f"{donde}.patio_min_m2_por_unidades[{i}]"
            f = _dict(f, w)
            filas.append((_ent(_req(f, "desde", w), f"{w}.desde", opcional=False), _ent(_req(f, "hasta", w), f"{w}.hasta", opcional=False),
                          _num(_req(f, "m2", w), f"{w}.m2", opcional=False)))
        poner("patio_min_m2_por_unidades", tuple(filas), "oguc.json (bloque)")
    elif mt := re.search(r"(\d+) m2 para 5 a 8, (\d+) m2 para 9 a 12", resumen):
        base = _num(sec.get("patio_min_m2_hasta_4_viviendas"), f"{donde}.patio_min_m2_hasta_4_viviendas") or 36.0
        poner("patio_min_m2_por_unidades", ((1, 4, base), (5, 8, float(mt.group(1))), (9, 12, float(mt.group(2)))),
              "resumen del art. 6.2.9 en oguc.json")
    else:
        base = _num(sec.get("patio_min_m2_hasta_4_viviendas"), f"{donde}.patio_min_m2_hasta_4_viviendas") or 36.0
        poner("patio_min_m2_por_unidades", ((1, 4, base), (5, 8, 60.0), (9, 12, 90.0)), "fijo en el código")
    # N° 4: «el muro de adosamiento se podrá construir a una distancia máxima de 0,5 m del deslinde»
    if "adosamiento_distancia_max_m" in sec:
        poner("adosamiento_distancia_max_m", _num(sec["adosamiento_distancia_max_m"], f"{donde}.adosamiento_distancia_max_m"),
              "oguc.json (bloque)")
    elif mt := re.search(r"hasta cuatro unidades, el muro de adosamiento se podrá construir a una distancia máxima de "
                         r"(\d+(?:,\d+)?) m del deslinde", lit):
        poner("adosamiento_distancia_max_m", float(mt.group(1).replace(",", ".")), "texto literal del art. 6.2.9")
    else:
        poner("adosamiento_distancia_max_m", None, "no se encontró en oguc.json: el muro debe ir contiguo al deslinde")
    # inciso primero: «la construcción simultánea de hasta cuatro nuevas viviendas en aquellos predios donde no
    # existieren en él edificaciones» (tope de un predio de hasta 4 unidades, también sobre 200 m²)
    if sec.get("unidades_max_nuevas") is not None:
        poner("unidades_max_nuevas", _ent(sec["unidades_max_nuevas"], f"{donde}.unidades_max_nuevas"), "oguc.json (bloque)")
    elif (mt := re.search(r"simultánea de hasta (\w+) nuevas viviendas en aquellos predios", lit)) and mt.group(1) in _NUMEROS_ES:
        poner("unidades_max_nuevas", _NUMEROS_ES[mt.group(1)], "texto literal del art. 6.2.9")
    else:
        poner("unidades_max_nuevas", 4, "fijo en el código")
    out["origen_valores"] = origen
    return out


def _regimen_629(sec: dict[str, Any], donde: str, texto_629: dict[str, Any] | None = None) -> Regimen629:
    bandas = []
    for i, b in enumerate(_lista(_req(sec, "unidades_max_por_superficie", donde), f"{donde}.unidades_max_por_superficie")):  # type: ignore[arg-type]
        w = f"{donde}.unidades_max_por_superficie[{i}]"
        b = _dict(b, w)
        bandas.append(BandaUnidades(
            desde_m2=_num(_req(b, "desde_m2", w), f"{w}.desde_m2", opcional=False),  # type: ignore[arg-type]
            hasta_m2=_num(_req(b, "hasta_m2", w), f"{w}.hasta_m2"),
            incluye_hasta=bool(_bool(b.get("incluye_hasta"), f"{w}.incluye_hasta")),
            unidades_max=_ent(_req(b, "unidades_max", w), f"{w}.unidades_max"),
            nota=_txt(b.get("nota"), f"{w}.nota"),
        ))
    w = f"{donde}.adosamiento"
    ados = _dict(_req(sec, "adosamiento", donde), w)
    por_pisos_raw = _dict(_req(ados, "altura_max_m_por_pisos", w), f"{w}.altura_max_m_por_pisos")  # type: ignore[arg-type]
    por_pisos = {}
    for k, v in por_pisos_raw.items():  # type: ignore[union-attr]
        if not str(k).isdigit():
            raise ErrorDatos(f"{w}.altura_max_m_por_pisos: clave {k!r} no es un número de pisos")
        por_pisos[int(k)] = _num(v, f"{w}.altura_max_m_por_pisos.{k}", opcional=False)
    w = f"{donde}.distanciamiento_m"
    dist = _dict(_req(sec, "distanciamiento_m", donde), w)
    conds = []
    for i, c in enumerate(_lista(_req(sec, "condiciones", donde), f"{donde}.condiciones")):  # type: ignore[arg-type]
        wc = f"{donde}.condiciones[{i}]"
        c = _dict(c, wc)
        ver = _txt(_req(c, "verificable", wc), f"{wc}.verificable", opcional=False)
        if ver not in ("motor", "por_confirmar"):
            raise ErrorDatos(f"{wc}.verificable: se esperaba «motor» o «por_confirmar» y vino {ver!r}")
        conds.append(CondicionRegimen(_txt(_req(c, "id", wc), f"{wc}.id", opcional=False),  # type: ignore[arg-type]
                                      _txt(_req(c, "texto", wc), f"{wc}.texto", opcional=False), ver))  # type: ignore[arg-type]
    no_aplican = _lista_txt(_req(sec, "no_aplican_del_plan", donde), f"{donde}.no_aplican_del_plan") or []
    conocidos = {"cos", "cc", "altura_max", "densidad", "sdpm", "antejardin", "distanciamiento", "rasante"}
    raros = [x for x in no_aplican if x not in conocidos]
    if raros:
        raise ErrorDatos(f"{donde}.no_aplican_del_plan: no sé qué chequeo es {raros} (conozco {sorted(conocidos)})")
    fuente = _fuente(sec.get("fuente"), f"{donde}.fuente")
    extra = _valores_629_mas_de_4(sec, texto_629 or {}, donde)
    return Regimen629(**extra,  # type: ignore[arg-type]
        superficie_predio_min_m2=_num(_req(sec, "superficie_predio_min_m2", donde), f"{donde}.superficie_predio_min_m2", opcional=False),  # type: ignore[arg-type]
        unidades_max_por_superficie=bandas,
        pisos_max_hasta_4_unidades=_ent(_req(sec, "pisos_max_hasta_4_unidades", donde), f"{donde}.pisos_max_hasta_4_unidades", opcional=False),  # type: ignore[arg-type]
        adosamiento=ReglaAdosamiento(
            pct_max_deslinde=_num(_req(ados, "porcentaje_max_deslinde", w), f"{donde}.adosamiento.porcentaje_max_deslinde", opcional=False),  # type: ignore[arg-type]
            altura_max_m_por_pisos=por_pisos, articulo="6.2.9", fuente=fuente,
        ),
        distanciamiento_con_vano_m=_num(_req(dist, "con_vano", w), f"{w}.con_vano", opcional=False),  # type: ignore[arg-type]
        distanciamiento_sin_vano_m=_num(_req(dist, "sin_vano", w), f"{w}.sin_vano", opcional=False),  # type: ignore[arg-type]
        distanciamiento_solo_vecinos=bool(_bool(dist.get("solo_hacia_predios_vecinos"), f"{w}.solo_hacia_predios_vecinos")),  # type: ignore[union-attr]
        antejardin_min_m=_num(_req(sec, "antejardin_min_m", donde), f"{donde}.antejardin_min_m", opcional=False),  # type: ignore[arg-type]
        patio_min_m2=_num(_req(sec, "patio_min_m2_hasta_4_viviendas", donde), f"{donde}.patio_min_m2_hasta_4_viviendas", opcional=False),  # type: ignore[arg-type]
        no_aplican_del_plan=no_aplican, condiciones=conds,
        rasantes=_txt(sec.get("rasantes"), f"{donde}.rasantes"), fuente=fuente,
        version_norma=_txt(sec.get("version_norma"), f"{donde}.version_norma"),
    )


def _definiciones(sec: dict[str, Any], donde: str) -> dict[str, str]:
    out = {}
    for k, v in sec.items():
        w = f"{donde}.{k}"
        v = _dict(v, w)
        out[k] = _txt(_req(v, "texto", w), f"{w}.texto", opcional=False)  # type: ignore[arg-type]
    return out


# --------------------------------------------------------------------------- Normativa: zonas térmicas y sísmicas

# «D si altitud < 2.000 msnm; H si altitud ≥ 2.000 msnm»: la única regla que el motor resuelve sola.
_RE_ALTITUD = re.compile(r"\b([A-I]) si altitud\s*(<|≥|>=)\s*([\d.]+)\s*msnm")


def _por_altitud(regla: str | None) -> tuple[tuple[str, str, float], ...] | None:
    if not regla or "meridiano" in regla.lower():
        return None
    piezas = _RE_ALTITUD.findall(regla)
    if len(piezas) != 2:
        return None
    out = tuple((z, "≥" if op in ("≥", ">=") else "<", float(v.replace(".", ""))) for z, op, v in piezas)
    ops = {o for _, o, _ in out}
    if ops != {"<", "≥"} or out[0][2] != out[1][2]:
        return None
    return out


def _termicas(d: Any, ruta: str) -> tuple[dict[str, ComunaTermica], Fuente | None]:
    d = _dict(d, ruta)
    datos = _dict(_req(d, "datos", ruta), f"{ruta}.datos")  # type: ignore[arg-type]
    comunas = _dict(_req(datos, "comunas", f"{ruta}.datos"), f"{ruta}.datos.comunas")  # type: ignore[arg-type]
    out = {}
    for nombre, f in comunas.items():  # type: ignore[union-attr]
        w = f"{ruta}.datos.comunas.{nombre}"
        f = _dict(f, w)
        zona = _req(f, "zona", w)  # type: ignore[arg-type]
        zona = None if zona is None else _letra(zona, f"{w}.zona", _LETRAS_TERMICAS)
        posibles = _lista(f.get("posibles_zonas"), f"{w}.posibles_zonas", opcional=True)  # type: ignore[union-attr]
        posibles = [_letra(x, f"{w}.posibles_zonas[{i}]", _LETRAS_TERMICAS) for i, x in enumerate(posibles)] if posibles else None
        if zona is None and not posibles:
            raise ErrorDatos(f"{w}: zona null sin posibles_zonas: no sé qué significa")
        regla = _txt(f.get("regla"), f"{w}.regla")  # type: ignore[union-attr]
        out[normalizar(nombre)] = ComunaTermica(
            comuna=nombre, region_codigo=_region(f.get("region_codigo"), f"{w}.region_codigo"),  # type: ignore[union-attr]
            zona=zona, posibles_zonas=posibles, regla=regla, por_altitud=_por_altitud(regla),
            fuente=_fuente(f.get("fuente"), f"{w}.fuente"),  # type: ignore[union-attr]
        )
    return out, _fuente(d.get("fuente"), f"{ruta}.fuente")  # type: ignore[union-attr]


def _sismicas(d: Any, ruta: str) -> tuple[dict[str, ComunaSismica], Fuente | None, list[str]]:
    d = _dict(d, ruta)
    datos = _dict(_req(d, "datos", ruta), f"{ruta}.datos")  # type: ignore[arg-type]
    comunas = _dict(_req(datos, "comunas", f"{ruta}.datos"), f"{ruta}.datos.comunas")  # type: ignore[arg-type]
    out = {}
    for nombre, f in comunas.items():  # type: ignore[union-attr]
        w = f"{ruta}.datos.comunas.{nombre}"
        f = _dict(f, w)
        zs = _ent(_req(f, "zona_sismica", w), f"{w}.zona_sismica")  # type: ignore[arg-type]
        if zs is not None and zs not in (1, 2, 3):
            raise ErrorDatos(f"{w}.zona_sismica: NCh433 tiene zonas 1, 2 y 3; vino {zs}")
        posibles = _lista(f.get("posibles_zonas"), f"{w}.posibles_zonas", opcional=True)  # type: ignore[union-attr]
        out[normalizar(nombre)] = ComunaSismica(
            comuna=nombre, region_codigo=_region(f.get("region_codigo"), f"{w}.region_codigo"),  # type: ignore[union-attr]
            zona_sismica=zs,
            posibles_zonas=[_ent(x, f"{w}.posibles_zonas[{i}]", opcional=False) for i, x in enumerate(posibles)] if posibles else None,  # type: ignore[misc]
            origen=_txt(f.get("origen"), f"{w}.origen"), fuente=_fuente(f.get("fuente"), f"{w}.fuente"),  # type: ignore[union-attr]
        )
    tipos = _dict(datos.get("tipos_suelo"), f"{ruta}.datos.tipos_suelo", opcional=True)  # type: ignore[union-attr]
    suelos = sorted(tipos) if tipos else list(_LETRAS_SUELO)
    if any(s not in _LETRAS_SUELO for s in suelos):
        raise ErrorDatos(f"{ruta}.datos.tipos_suelo: tipos desconocidos {suelos}")
    return out, _fuente(d.get("fuente"), f"{ruta}.fuente"), suelos  # type: ignore[union-attr]


# Art. 2.6.3: «Excepcionalmente, para las Regiones de Arica y Parinacota, de Tarapacá, de Antofagasta, de
# Aysén … y de Magallanes …, los Planes Reguladores Comunales podrán disponer menores exigencias.»
REGIONES_PLAN_MENOS_EXIGENTE_OGUC = ("15", "01", "02", "11", "12")
_NOMBRES_REGION = {"arica": "15", "tarapac": "01", "antofagasta": "02", "ays": "11", "magallanes": "12",
                   "atacama": "03", "coquimbo": "04", "valpara": "05", "higgins": "06", "maule": "07", "biob": "08",
                   "araucan": "09", "los lagos": "10", "metropolitana": "13", "los r": "14", "uble": "16"}


def _regiones_excepcion(sec: dict[str, Any], datos: dict[str, Any]) -> tuple[tuple[str, ...], str]:
    """Regiones donde el plan puede pedir menos que la OGUC (art. 2.6.3): clave
    `regiones_plan_puede_exigir_menos` si existe; si no, se leen del texto literal; si no, la constante."""
    for fuente_sec in (sec, datos.get("rasantes") or {}):
        v = fuente_sec.get("regiones_plan_puede_exigir_menos") if isinstance(fuente_sec, dict) else None
        if v:
            return tuple(_region(x, "regiones_plan_puede_exigir_menos") for x in v), "oguc.json (clave)"  # type: ignore[misc]
    for fuente_sec in (sec, datos.get("rasantes") or {}):
        lit = str(fuente_sec.get("texto_literal") or "") if isinstance(fuente_sec, dict) else ""
        mt = re.search(r"Excepcionalmente, para las Regiones (.+?) podrán disponer menores exigencias", lit, re.S)
        if mt:
            frase = normalizar(mt.group(1))
            cods = [c for nombre, c in _NOMBRES_REGION.items() if normalizar(nombre) in frase]
            if cods:
                return tuple(sorted(set(cods), key=cods.index)), "texto literal del art. 2.6.3 en oguc.json"
    return REGIONES_PLAN_MENOS_EXIGENTE_OGUC, "fijo en el código (OGUC art. 2.6.3)"


def normativa_desde_dicts(oguc: Any, termicas: Any, sismicas: Any, avisos: list[str] | None = None) -> Normativa:
    """Normativa desde los tres JSON de `normativa/`. Un archivo que falta deja aviso y sus chequeos
    quedan sin dato; un archivo con forma desconocida lanza `ErrorDatos`."""
    avisos = avisos if avisos is not None else []
    nv = Normativa(avisos=avisos)
    if oguc is None:
        avisos.append("Falta normativa/oguc.json: distanciamientos, rasantes y densidad OGUC quedan sin dato.")
    else:
        r = "oguc.json"
        oguc = _dict(oguc, r)
        nv.version_oguc = _txt(oguc.get("version"), f"{r}.version")  # type: ignore[union-attr]
        datos = _dict(_req(oguc, "datos", r), f"{r}.datos")  # type: ignore[arg-type]
        w = f"{r}.datos.distanciamientos"
        sec = _dict(_req(datos, "distanciamientos", f"{r}.datos"), w)  # type: ignore[arg-type]
        nv.tramos_distanciamiento = _tramos(sec, w)  # type: ignore[arg-type]
        nv.fuente_distanciamiento = _fuente(sec.get("fuente"), f"{w}.fuente")  # type: ignore[union-attr]
        nv.regiones_plan_menos_exigente, nv.origen_regiones_excepcion = _regiones_excepcion(sec, datos)  # type: ignore[arg-type]
        w = f"{r}.datos.rasantes"
        sec = _dict(_req(datos, "rasantes", f"{r}.datos"), w)  # type: ignore[arg-type]
        grados = _dict(_req(sec, "grados_por_region", w), f"{w}.grados_por_region")  # type: ignore[arg-type]
        for k, v in grados.items():  # type: ignore[union-attr]
            cod = _region(k, f"{w}.grados_por_region")
            if cod != k:
                raise ErrorDatos(f"{w}.grados_por_region: la clave {k!r} debe ser un código de región de 2 dígitos")
            nv.rasante_por_region[k] = _num(v, f"{w}.grados_por_region.{k}", opcional=False)  # type: ignore[assignment]
        nv.fuente_rasante = _fuente(sec.get("fuente"), f"{w}.fuente")  # type: ignore[union-attr]
        w = f"{r}.datos.adosamiento"
        nv.adosamiento = _adosamiento_general(_dict(_req(datos, "adosamiento", f"{r}.datos"), w), w)  # type: ignore[arg-type]
        w = f"{r}.datos.densidad"
        sec = _dict(_req(datos, "densidad", f"{r}.datos"), w)  # type: ignore[arg-type]
        nv.habitantes_por_vivienda = _num(_req(sec, "habitantes_por_vivienda", w), f"{w}.habitantes_por_vivienda", opcional=False)  # type: ignore[arg-type]
        sup = _txt(_req(sec, "superficie_de_calculo", w), f"{w}.superficie_de_calculo", opcional=False)  # type: ignore[arg-type]
        if sup not in ("bruta", "neta"):
            raise ErrorDatos(f"{w}.superficie_de_calculo: se esperaba «bruta» o «neta» y vino {sup!r}")
        nv.superficie_densidad = sup  # type: ignore[assignment]
        if sup == "bruta":
            tope = _num(sec.get("franja_bruta_max_m"), f"{w}.franja_bruta_max_m")  # type: ignore[union-attr]
            if tope is None:
                texto = _txt(_req(sec, "superficie_bruta_incluye", w), f"{w}.superficie_bruta_incluye", opcional=False)  # type: ignore[arg-type]
                if "30 m" not in texto:  # type: ignore[operator]
                    raise ErrorDatos(f"{w}.superficie_bruta_incluye ya no habla de la franja de 30 m: "
                                     "agregue «franja_bruta_max_m» o actualice FRANJA_BRUTA_MAX_M_OGUC")
                tope = FRANJA_BRUTA_MAX_M_OGUC
            nv.franja_bruta_max_m = tope
        nv.fuente_densidad = _fuente(sec.get("fuente"), f"{w}.fuente")  # type: ignore[union-attr]
        if "definiciones" in datos:  # type: ignore[operator]
            nv.definiciones = _definiciones(_dict(datos["definiciones"], f"{r}.datos.definiciones"), f"{r}.datos.definiciones")  # type: ignore[index, arg-type]
        if "densificacion_predial_6_2_9" in datos:  # type: ignore[operator]
            w = f"{r}.datos.densificacion_predial_6_2_9"
            entrada = next((x for x in (datos.get("excepciones_vivienda_social") or [])  # type: ignore[union-attr]
                            if isinstance(x, dict) and str(x.get("articulo")) == "6.2.9"), None)
            nv.regimen_6_2_9 = _regimen_629(_dict(datos["densificacion_predial_6_2_9"], w), w, entrada)  # type: ignore[index, arg-type]
        else:
            avisos.append("oguc.json no trae densificacion_predial_6_2_9: el régimen art. 6.2.9 no se puede verificar.")
    if termicas is None:
        avisos.append("Falta normativa/zonas-termicas.json: la zona térmica queda sin dato.")
    else:
        nv.termicas, nv.fuente_termica = _termicas(termicas, "zonas-termicas.json")
    if sismicas is None:
        avisos.append("Falta normativa/zonas-sismicas.json: la zona sísmica queda sin dato.")
    else:
        nv.sismicas, nv.fuente_sismica, nv.tipos_suelo = _sismicas(sismicas, "zonas-sismicas.json")
    return nv


# --------------------------------------------------------------------------- Handoff


UNIDADES_PRECIO = ("m", "m2", "m3", "un", "kg", "gl")
# el estudio muestra las unidades en mayúscula (ML, M2, UN) en sus otras respuestas
_UNIDAD_ALIAS = {"ml": "m"}


def _unidad_precio(u: str | None) -> str | None:
    if u is None:
        return None
    u = u.strip().lower()
    return _UNIDAD_ALIAS.get(u, u)


def _es_sintetico(fuentes: list[str]) -> bool:
    """El estudio marca sus datos de demostración en el texto de cada fuente («(dato sintético)»)."""
    return bool(fuentes) and all("sintétic" in f.lower() or "sintetic" in f.lower() or "ficticio" in f.lower()
                                 for f in fuentes)


def handoff_desde_dict(d: dict[str, Any], ruta: str | None = None) -> Handoff:
    """Archivo de traspaso de los pasos 01–06 (contrato acordado con el equipo de datos)."""
    r = ruta or "handoff"
    d = _dict(d, r)  # type: ignore[assignment]
    precios = []
    for i, p in enumerate(_lista(d.get("precios_uf"), f"{r}.precios_uf", opcional=True) or []):
        w = f"{r}.precios_uf[{i}]"
        p = _dict(p, w)
        # Una compra de materiales (la de Lota) trae precios sin unidad o en unidades que Cady no usa (saco, par,
        # tineta): no son un error del traspaso. Cady solo valoriza complementos en su vocabulario, así que los salta.
        cruda = p.get("unidad")  # type: ignore[union-attr]
        unidad = _unidad_precio(cruda) if isinstance(cruda, str) else None
        if not unidad or unidad not in UNIDADES_PRECIO:
            continue
        fuentes = []
        for k, f in enumerate(_lista(p.get("fuentes"), f"{w}.fuentes", opcional=True) or []):  # type: ignore[union-attr]
            fu = _fuente(f, f"{w}.fuentes[{k}]")
            if fu:
                fuentes.append(fu.texto or fu.url or "")
        precios.append(Precio(
            codigo_nb=_txt(_req(p, "codigo_nb", w), f"{w}.codigo_nb", opcional=False).strip(),  # type: ignore[arg-type, union-attr]
            region=_region(p.get("region"), f"{w}.region"),  # type: ignore[union-attr]
            unidad=unidad, uf_por_unidad=_num(_req(p, "uf_por_unidad", w), f"{w}.uf_por_unidad"),  # type: ignore[arg-type]
            n_registros=_ent(p.get("n_registros"), f"{w}.n_registros"),  # type: ignore[union-attr]
            historia_insuficiente=bool(_bool(p.get("historia_insuficiente"), f"{w}.historia_insuficiente")),  # type: ignore[union-attr]
            fuentes=tuple(fuentes), fecha=_txt(p.get("fecha"), f"{w}.fecha"),  # type: ignore[union-attr]
            ficticio=bool(_bool(p.get("ficticio"), f"{w}.ficticio")) or _es_sintetico(fuentes),  # type: ignore[union-attr]
        ))
    pesos = _dict(d.get("pesos_mandante"), f"{r}.pesos_mandante", opcional=True)  # type: ignore[union-attr]
    pesos_n = None
    if pesos is not None:
        pesos_n = {str(k): _num(v, f"{r}.pesos_mandante.{k}", opcional=False) for k, v in pesos.items()}
        total = sum(pesos_n.values())  # type: ignore[arg-type]
        if abs(total - 100) > 0.5:
            raise ErrorDatos(f"{r}.pesos_mandante: los pesos suman {total}, no 100")
    uf = _dict(d.get("uf_del_dia"), f"{r}.uf_del_dia", opcional=True)  # type: ignore[union-attr]
    if uf is not None:
        _num(_req(uf, "valor_clp", f"{r}.uf_del_dia"), f"{r}.uf_del_dia.valor_clp", opcional=False)
        f_uf = _fuente(uf.get("fuente"), f"{r}.uf_del_dia.fuente")  # texto (contrato) u objeto {texto, url} (estudio)
        uf = {**uf, "fuente": (f_uf.texto or f_uf.url) if f_uf else None}
    return Handoff(
        licitacion=_dict(d.get("licitacion"), f"{r}.licitacion", opcional=True) or {},  # type: ignore[union-attr]
        proyecto_tipo=_dict(d.get("proyecto_tipo"), f"{r}.proyecto_tipo", opcional=True) or {},  # type: ignore[union-attr]
        uf_del_dia=uf, precios=precios, pesos_mandante=pesos_n, ruta=ruta,  # type: ignore[arg-type]
        ficticio=bool(_bool(d.get("ficticio"), f"{r}.ficticio")) or (bool(precios) and all(p.ficticio for p in precios)),
    )


def combinar_handoff(vivo: Handoff, respaldo: Handoff | None) -> Handoff:
    """Traspaso del estudio (pasos 01–06) completado con el archivo de ejemplo.

    Del estudio salen la licitación, la UF, los pesos y los precios que tenga. Los códigos que el
    estudio no trae se toman del archivo de ejemplo, que es ficticio: cada uno sigue marcado como tal.
    """
    if respaldo is None:
        return vivo
    import dataclasses

    con_precio = {p.codigo_nb for p in vivo.precios}
    # si todo el archivo es de ejemplo, cada precio que se toma de él lo dice
    extra = [dataclasses.replace(p, ficticio=p.ficticio or respaldo.ficticio)
             for p in respaldo.precios if p.codigo_nb not in con_precio]
    return Handoff(
        licitacion=vivo.licitacion or respaldo.licitacion,
        proyecto_tipo=vivo.proyecto_tipo or respaldo.proyecto_tipo,
        uf_del_dia=vivo.uf_del_dia or respaldo.uf_del_dia,
        precios=[*vivo.precios, *extra],
        pesos_mandante=vivo.pesos_mandante or respaldo.pesos_mandante,
        ruta=f"{vivo.ruta} + {respaldo.ruta} (códigos que el estudio no trae)" if extra else vivo.ruta,
        ficticio=vivo.ficticio,
        origen=vivo.origen,
        codigos_de_respaldo=tuple(sorted({p.codigo_nb for p in extra})),
    )


def handoff_desde_url(url: str, timeout: float = 8.0) -> Handoff:
    """`GET` del contexto CAD del estudio (`/api/estudio/licitaciones/{id}/contexto-cad`)."""
    import urllib.request

    pedido = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "nextbrick-cad"})
    with urllib.request.urlopen(pedido, timeout=timeout) as resp:  # noqa: S310 (URL dada por quien despliega)
        cuerpo = json.loads(resp.read().decode("utf-8"))
    h = handoff_desde_dict(cuerpo, url)
    h.origen = "url"
    return h


def handoff_desde_estudio(licitacion: str | None = None, preset: str | None = None) -> Handoff | None:
    """El mismo contexto, llamando al módulo del estudio en este proceso. None si no está instalado."""
    import importlib
    import importlib.util

    if importlib.util.find_spec("nextbrick_estudio") is None:
        return None
    api = importlib.import_module("nextbrick_estudio.api")
    if licitacion is None:
        from nextbrick_estudio.config import LICITACION_DEMO  # type: ignore[import-not-found]

        licitacion = Path(LICITACION_DEMO).name
    preset = preset or PRESET_POR_OMISION
    # lo mismo que entregaría por HTTP (el estudio devuelve tuplas y modelos donde el JSON tiene listas)
    cuerpo = json.loads(json.dumps(api.servicio_por_defecto().contexto_cad(licitacion, preset), default=str))
    h = handoff_desde_dict(cuerpo, f"estudio: licitación {licitacion}, preset {preset}")
    h.origen = "estudio"
    return h


# --------------------------------------------------------------------------- Datos


class Datos:
    """Acceso a todos los datos del motor, con caché. Crear con `Datos()` o `Datos("ruta/a/data")`.

    Cada conjunto se lee la primera vez que se pide. Un archivo con forma desconocida lanza
    `ErrorDatos`; un archivo que falta deja un aviso en `avisos` y sus chequeos quedan sin dato.
    """

    def __init__(self, raiz: str | Path | None = None, *, handoff: str | Path | None = None,
                 handoff_url: str | None = None, estudio: bool | None = None):
        self.raiz = directorio_datos(raiz)
        self.avisos: list[str] = []
        # Traspaso de los pasos 01–06 (precios, pesos, UF), en este orden:
        # 1. un archivo (argumento o $NEXTBRICK_CAD_HANDOFF), tal cual;
        # 2. el contexto CAD del estudio por HTTP ($NEXTBRICK_CAD_HANDOFF_URL), o
        # 3. llamando al módulo del estudio en este proceso, si está instalado ($NEXTBRICK_CAD_HANDOFF_ESTUDIO=0 lo apaga);
        #    en 2 y 3, los códigos que el estudio no trae salen del archivo de ejemplo (ficticio);
        # 4. el archivo de ejemplo en handoff/.
        h = handoff or os.environ.get(ENV_HANDOFF)
        self.ruta_handoff: Path | None = Path(h).expanduser().resolve() if h else None
        self.handoff_url = handoff_url if handoff_url is not None else os.environ.get(ENV_HANDOFF_URL) or None
        self.usar_estudio = estudio if estudio is not None else os.environ.get(ENV_HANDOFF_ESTUDIO, "1") != "0"

    def _rel(self, ruta: Path) -> str:
        try:
            return str(ruta.relative_to(self.raiz))
        except ValueError:
            return str(ruta)

    # -- VIT
    @cached_property
    def _vits(self) -> dict[str, Vit]:
        out: dict[str, Vit] = {}
        for ruta in sorted((self.raiz / "vit").glob("*.json")):
            v = vit_desde_dict(_leer_json(ruta), self._rel(ruta))
            if v.id in out:
                raise ErrorDatos(f"{self._rel(ruta)}: la VIT {v.id!r} está repetida")
            out[v.id] = v
        return out

    def vits(self) -> dict[str, Vit]:
        return self._vits

    def vit(self, vit_id: str) -> Vit:
        try:
            return self._vits[vit_id]
        except KeyError:
            raise KeyError(f"No existe la VIT {vit_id!r}. Disponibles: {sorted(self._vits)}") from None

    # -- Lotes
    @cached_property
    def _lotes(self) -> dict[str, Lote]:
        out: dict[str, Lote] = {}
        for ruta in sorted((self.raiz / "lotes").glob("*.json")):
            r = self._rel(ruta)
            d = _dict(_leer_json(ruta), r)
            for k, f in enumerate(_lista(_req(d, "lotes", r), f"{r}.lotes")):  # type: ignore[arg-type]
                lt = lote_desde_dict(f, f"{r}.lotes[{k}]")
                if lt.id in out:
                    raise ErrorDatos(f"{r}: el lote {lt.id!r} está repetido")
                out[lt.id] = lt
        return out

    def lotes(self) -> dict[str, Lote]:
        return self._lotes

    def lote(self, lote_id: str) -> Lote:
        try:
            return self._lotes[lote_id]
        except KeyError:
            raise KeyError(f"No existe el lote {lote_id!r}. Disponibles: {sorted(self._lotes)}") from None

    # -- Contexto geográfico (OSM): solo para dibujar
    @cached_property
    def _contextos(self) -> dict[str, Any]:
        return {}

    def contexto_de(self, lote_id: str):
        """Entorno del lote (calles, edificios, agua, verde de OpenStreetMap) en metros del lote, o None si
        no hay `contexto/<lote_id>.json`. Solo para dibujar: ningún chequeo lo usa. Ver `contexto.Contexto`."""
        if not isinstance(lote_id, str) or not re.fullmatch(r"[\w.-]+", lote_id) or lote_id.startswith("."):
            return None  # un id raro no es un nombre de archivo
        if lote_id not in self._contextos:
            ruta = self.raiz / "contexto" / f"{lote_id}.json"
            d = _leer_json(ruta)
            self._contextos[lote_id] = None if d is None else contexto_desde_dict(d, self._rel(ruta), lote_id)
        return self._contextos[lote_id]

    # -- Zonas
    @cached_property
    def _geo(self) -> list[tuple[Any, Zona]]:
        """(geometría lon/lat, zona) por cada Feature (una por variante de zona)."""
        out = []
        for ruta in sorted((self.raiz / "zonas").glob("*.geojson")):
            r = self._rel(ruta)
            d = _dict(_leer_json(ruta), r)
            if _req(d, "type", r) != "FeatureCollection":  # type: ignore[arg-type]
                raise ErrorDatos(f"{r}: se esperaba una FeatureCollection")
            for k, feat in enumerate(_lista(_req(d, "features", r), f"{r}.features")):  # type: ignore[arg-type]
                w = f"{r}.features[{k}]"
                feat = _dict(feat, w)
                try:
                    geom = shape(_dict(_req(feat, "geometry", w), f"{w}.geometry"))  # type: ignore[arg-type]
                except (ValueError, TypeError, AttributeError) as e:
                    raise ErrorDatos(f"{w}.geometry: geometría que no se puede leer ({e})") from e
                out.append((geom, zona_desde_props(_req(feat, "properties", w), f"{w}.properties")))  # type: ignore[arg-type]
        return out

    @cached_property
    def _zonas(self) -> list[Zona]:
        """Una zona por (comuna, zona): la de `indice.json` (la variante de mayor superficie)."""
        ruta = self.raiz / "zonas" / "indice.json"
        d = _leer_json(ruta)
        if d is None:
            vistas: dict[tuple[str, str], Zona] = {}
            for _, z in self._geo:
                vistas.setdefault((normalizar(z.comuna), normalizar_zona(z.zona)), z)
            return list(vistas.values())
        r = self._rel(ruta)
        return [zona_desde_props(f, f"{r}[{k}]") for k, f in enumerate(_lista(d, r))]  # type: ignore[arg-type]

    def zonas(self) -> list[Zona]:
        return self._zonas

    def zona(self, comuna: str | None, zona: str | None) -> Zona | None:
        """Zona por nombre (la variante del índice)."""
        if zona is None:
            return None
        c, z = normalizar(comuna), normalizar_zona(zona)
        for x in self._zonas:
            if normalizar_zona(x.zona) == z and (not c or normalizar(x.comuna) == c):
                return x
        for _, x in self._geo:
            if normalizar_zona(x.zona) == z and (not c or normalizar(x.comuna) == c):
                return x
        return None

    def zona_de_lote(self, lote: Lote) -> Zona | None:
        """Zona del lote. Si el nombre tiene varias variantes, manda la que contiene el `centro` del lote."""
        if lote.zona is not None and lote.centro is not None:
            c, z = normalizar(lote.comuna), normalizar_zona(lote.zona)
            p = Point(*lote.centro)
            for geom, x in self._geo:
                if normalizar_zona(x.zona) == z and (not c or normalizar(x.comuna) == c) and geom.covers(p):
                    return x
        z = self.zona(lote.comuna, lote.zona)
        if z is None and lote.centro is not None:
            z = self.zona_en_punto(*lote.centro)
        return z

    def zona_en_punto(self, lon: float, lat: float) -> Zona | None:
        p = Point(lon, lat)
        for geom, z in self._geo:
            if geom.covers(p):
                return z
        return None

    # -- Normativa
    @cached_property
    def _normativa(self) -> Normativa:
        base = self.raiz / "normativa"
        av: list[str] = []
        nv = normativa_desde_dicts(
            _leer_json(base / "oguc.json"), _leer_json(base / "zonas-termicas.json"),
            _leer_json(base / "zonas-sismicas.json"), av,
        )
        self.avisos.extend(av)
        return nv

    def normativa(self) -> Normativa:
        return self._normativa

    # -- Complementos
    @cached_property
    def _fichas(self) -> list[dict[str, Any]]:
        ruta = self.raiz / "complementos" / "alternativas.json"
        d = _leer_json(ruta)
        if d is None:
            self.avisos.append("Falta complementos/alternativas.json: las fichas de complemento quedan sin alternativas.")
            return []
        r = self._rel(ruta)
        fichas = _lista(_req(_dict(d, r), "fichas", r), f"{r}.fichas")  # type: ignore[arg-type]
        for k, f in enumerate(fichas):  # type: ignore[arg-type]
            w = f"{r}.fichas[{k}]"
            _txt(_req(_dict(f, w), "id", w), f"{w}.id", opcional=False)  # type: ignore[arg-type]
            _lista(f.get("alternativas"), f"{w}.alternativas", opcional=True)
        return fichas  # type: ignore[return-value]

    def fichas(self) -> list[dict[str, Any]]:
        return self._fichas

    # -- Handoff
    @cached_property
    def _handoff(self) -> Handoff | None:
        """Traspaso de los pasos 01–06 (ver el orden en `__init__`)."""
        if self.ruta_handoff is not None:
            if not self.ruta_handoff.exists():
                raise ErrorDatos(f"No existe el archivo de traspaso {self.ruta_handoff} (NEXTBRICK_CAD_HANDOFF)")
            return handoff_desde_dict(_leer_json(self.ruta_handoff), str(self.ruta_handoff))
        respaldo = self._handoff_archivo()
        vivo = self._handoff_vivo()
        if vivo is not None:
            return combinar_handoff(vivo, respaldo)
        if respaldo is None:
            self.avisos.append("No hay archivo en handoff/: los complementos quedan sin precio.")
        return respaldo

    def _handoff_archivo(self) -> Handoff | None:
        """`handoff/ejemplo-pasos-01-06.json` o, si no está, el primer JSON de `handoff/`."""
        carpeta = self.raiz / "handoff"
        preferido = carpeta / "ejemplo-pasos-01-06.json"
        rutas = ([preferido] if preferido.exists() else []) + [p for p in sorted(carpeta.glob("*.json")) if p != preferido]
        for ruta in rutas:
            return handoff_desde_dict(_leer_json(ruta), self._rel(ruta))
        return None

    def _handoff_vivo(self) -> Handoff | None:
        """El contexto CAD del estudio, por URL o en este proceso. Si falla, aviso y None (queda el archivo)."""
        try:
            if self.handoff_url:
                return handoff_desde_url(self.handoff_url)
            if self.usar_estudio:
                return handoff_desde_estudio(os.environ.get(ENV_LICITACION) or None,
                                             os.environ.get(ENV_PRESET) or None)
        except Exception as e:  # noqa: BLE001 — el estudio es opcional: sin él se usa el archivo de ejemplo
            donde = self.handoff_url or "el módulo del estudio"
            self.avisos.append(f"No se pudo leer el traspaso desde {donde} ({type(e).__name__}: {e}); "
                               "se usa el archivo de ejemplo.")
        return None

    def handoff(self) -> Handoff | None:
        return self._handoff

    def resumen(self) -> dict[str, Any]:
        nv = self.normativa()
        return {
            "directorio": str(self.raiz),
            "vit": sorted(self.vits()),
            "lotes": sorted(self.lotes()),
            "zonas": len(self.zonas()),
            "zonas_con_geometria": len(self._geo),
            "tramos_distanciamiento": len(nv.tramos_distanciamiento),
            "rasante_regiones": len(nv.rasante_por_region),
            "comunas_termicas": len(nv.termicas),
            "comunas_sismicas": len(nv.sismicas),
            "regimen_6_2_9": nv.regimen_6_2_9 is not None,
            "fichas": [f.get("id") for f in self.fichas()],
            "handoff": self.handoff().ruta if self.handoff() else None,
            "handoff_origen": self.handoff().origen if self.handoff() else None,
            "handoff_codigos_de_respaldo": list(self.handoff().codigos_de_respaldo) if self.handoff() else [],
            "precios_ficticios": bool(self.handoff() and self.handoff().ficticio),
            "avisos": list(dict.fromkeys(self.avisos)),
        }


_CACHE: dict[tuple, Datos] = {}


def cargar_datos(raiz: str | Path | None = None, *, recargar: bool = False) -> Datos:
    """Datos con caché por directorio (y archivo de traspaso). `recargar=True` vuelve a leer los archivos."""
    ruta = directorio_datos(raiz)
    clave = (ruta, os.environ.get(ENV_HANDOFF), os.environ.get(ENV_HANDOFF_URL), os.environ.get(ENV_HANDOFF_ESTUDIO),
             os.environ.get(ENV_LICITACION), os.environ.get(ENV_PRESET))
    if recargar or clave not in _CACHE:
        _CACHE[clave] = Datos(ruta)
    return _CACHE[clave]
