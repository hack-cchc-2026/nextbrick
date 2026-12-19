"""Operaciones del motor en JSON: lo que comparten el servidor MCP, la CLI y la API HTTP.

Cada función recibe `Datos` y argumentos simples, y devuelve dicts listos para `json.dumps`
(o texto/bytes para SVG y DXF). Los errores de uso (id desconocido, régimen inválido) son
`KeyError`/`ValueError` con mensaje en castellano; cada puerta los traduce a su manera.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Any

from .comparar import buscar_zonas as _buscar_zonas
from .comparar import comparar as _comparar
from .datos import Datos
from .emplazar import MODOS_DISTANCIAMIENTO, Posicion, emplazar
from .formato import lista_es, nombrar_regiones_en, normalizar_region, region_oficial
from .licitacion import bloque_resultado, licitacion_de
from .modelos import REGIMENES
from .motor import Evaluacion, EvaluacionAmbos, evaluar
from .verificar import origen_lote

REGIMENES_TODOS = (*REGIMENES, "ambos")


def a_json(obj: Any) -> Any:
    """Dataclasses, tuplas y demás → tipos JSON (sin el campo `crudo`, que repite el archivo)."""
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return {f.name: a_json(getattr(obj, f.name)) for f in dataclasses.fields(obj) if f.name != "crudo"}
    if isinstance(obj, dict):
        return {str(k): a_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [a_json(v) for v in obj]
    return obj


def validar_regimen(regimen: str, *, permitir_ambos: bool = True) -> str:
    validos = REGIMENES_TODOS if permitir_ambos else REGIMENES
    if regimen not in validos:
        raise ValueError(f"Régimen desconocido «{regimen}»: use uno de {', '.join(validos)}.")
    return regimen


def validar_modo(modo: str) -> str:
    if modo not in MODOS_DISTANCIAMIENTO:
        raise ValueError(f"Modo de distanciamiento desconocido «{modo}»: use uno de {', '.join(MODOS_DISTANCIAMIENTO)}.")
    return modo


def posicion_desde(d: dict[str, Any] | None) -> Posicion | None:
    """{"x": .., "y": .., "rotacion_grados": ..} → Posicion (metros del lote, grados antihorarios)."""
    if not d:
        return None
    try:
        return Posicion(float(d["x"]), float(d["y"]), float(d.get("rotacion_grados") or 0.0))
    except (KeyError, TypeError, ValueError) as e:
        raise ValueError("El emplazamiento debe ser {\"x\": metros, \"y\": metros, \"rotacion_grados\": grados}.") from e


# --------------------------------------------------------------------------- catálogo


def resumen_vit(v) -> dict[str, Any]:
    xs, ys = [p[0] for p in v.huella], [p[1] for p in v.huella]
    return {"id": v.id, "nombre": v.nombre, "fabricante": v.fabricante, "pisos": v.pisos,
            "altura_total_m": v.altura_total_m, "unidades": v.unidades,
            "huella_m": [round(max(xs) - min(xs), 2), round(max(ys) - min(ys), 2)],
            "sup_edificada_total_m2": v.sup_edificada_total_m2, "ficticio": v.ficticio}


def listar_vit(datos: Datos) -> list[dict[str, Any]]:
    return [resumen_vit(v) for _, v in sorted(datos.vits().items())]


def cargar_vit(datos: Datos, vit_id: str) -> dict[str, Any]:
    return a_json(datos.vit(vit_id))


def resumen_lote(lo) -> dict[str, Any]:
    return {"id": lo.id, "nombre": lo.nombre, "comuna": lo.comuna, "region_codigo": lo.region_codigo,
            "zona": lo.zona, "centro": {"lon": lo.centro[0], "lat": lo.centro[1]} if lo.centro else None,
            "ancho_calle_m": lo.ancho_calle_m, "ficticio": lo.ficticio,
            "historia": lo.crudo.get("historia") if isinstance(lo.crudo, dict) else None}


DEFINITIVOS = ("cabe", "cabe_con_complementos", "no_cabe")
"""Veredictos que no dependen de un dato que falta ni de una confirmación pendiente."""


def vista_demo(datos: Datos, *, regimen: str = "general", solo_reales: bool = False,
               con_complementos: bool = True) -> dict[str, Any]:
    """Los cruces vivienda–lote que se pueden mostrar sin asteriscos: los que tienen todos sus datos y por eso
    dicen «cabe» o «no cabe». Quedan fuera los «faltan datos» y los «sujeto a confirmación», y también los lotes
    a los que les falta algún dato aunque el veredicto ya sea «no cabe». Nada se inventa ni se cambia: es un filtro
    sobre lo mismo que responde `comparar_lotes`, y cada exclusión va contada con su motivo.

    Una vivienda entra si le queda al menos un lote. `solo_reales` saca los lotes de ejemplo (ficticios);
    `con_complementos=False` deja solo «cabe» y «no cabe» a secas."""
    validar_regimen(regimen)
    if regimen == "ambos":
        raise ValueError("La vista de demo va con un régimen a la vez: «general» o «art_6_2_9».")
    admitidos = tuple(v for v in DEFINITIVOS if con_complementos or v != "cabe_con_complementos")
    motivos = {"faltan_datos": "faltan datos del lote o de la zona",
               "cabe_sujeto_a_confirmacion": "depende de una confirmación pendiente",
               "cabe_con_complementos": "cabe, pero con complementos (se pidió solo «cabe» o «no cabe»)"}
    viviendas, excluidos = [], []
    for vit_id, vit in sorted(datos.vits().items()):
        filas = _comparar(datos, vit_id, None, regimen=regimen)["filas"]
        lotes = []
        for f in filas:
            lo = datos.lote(f["lote"])
            if solo_reales and lo.ficticio:
                motivo = "lote de ejemplo, ficticio"
            elif f["veredicto"] not in admitidos:
                motivo = motivos.get(f["veredicto"], f["veredicto"])
            elif f.get("sin_dato") or f.get("por_confirmar"):
                motivo = "le falta un dato o una confirmación, aunque el veredicto no cambie"
            else:
                motivo = None
            if motivo:
                excluidos.append({"vit": vit_id, "lote": f["lote"], "veredicto": f["veredicto"], "motivo": motivo})
                continue
            lotes.append({"lote": f["lote"], "nombre": lo.nombre, "comuna": lo.comuna, "zona": lo.zona,
                          "region_codigo": lo.region_codigo, "region": region_oficial(lo.region_codigo),
                          "ficticio": lo.ficticio, "origen": origen_lote(lo)["etiqueta"],
                          "veredicto": f["veredicto"], "cabe": f["veredicto"] != "no_cabe",
                          "titular": f["titular"], "fallas": f.get("fallas") or [],
                          "costo_complementos_uf": f.get("costo_complementos_uf")})
        if not lotes:
            continue
        lotes.sort(key=lambda x: (not x["cabe"], x["veredicto"] != "cabe", x["ficticio"], x["lote"]))
        caben = sum(1 for x in lotes if x["cabe"])
        viviendas.append({**resumen_vit(vit), "lotes": lotes, "caben": caben, "no_caben": len(lotes) - caben})
    viviendas.sort(key=lambda v: (v["caben"] == 0 or v["no_caben"] == 0, -v["caben"], v["id"]))
    por_motivo: dict[str, int] = {}
    for e in excluidos:
        por_motivo[e["motivo"]] = por_motivo.get(e["motivo"], 0) + 1
    n = sum(len(v["lotes"]) for v in viviendas)
    return para_personas({
        "regimen": regimen, "solo_reales": solo_reales, "con_complementos": con_complementos,
        "criterio": ("Solo los cruces con todos sus datos: dicen «cabe»"
                     + (", «cabe con complementos»" if con_complementos else "") + " o «no cabe». "
                     "Quedan fuera los que dependen de un dato que falta o de una confirmación pendiente."),
        "resumen": (f"{n} cruce{'s' if n != 1 else ''} en {len(viviendas)} vivienda{'s' if len(viviendas) != 1 else ''} tipo; "
                    f"{len(excluidos)} quedaron fuera."),
        "viviendas": viviendas,
        "lotes": sorted({x["lote"] for v in viviendas for x in v["lotes"]}),
        "excluidos": {"total": len(excluidos), "por_motivo": por_motivo, "detalle": excluidos},
    })


def listar_lotes(datos: Datos) -> list[dict[str, Any]]:
    return [resumen_lote(lo) for _, lo in sorted(datos.lotes().items())]


def buscar_lote(datos: Datos, lote_id: str | None = None, lon: float | None = None,
                lat: float | None = None) -> dict[str, Any]:
    """Un lote por id (con su zona), o la zona del plan regulador en un punto (lon, lat)."""
    if lote_id:
        lo = datos.lote(lote_id)
        z = datos.zona_de_lote(lo)
        return {"lote": a_json(lo), "historia": lo.crudo.get("historia") if isinstance(lo.crudo, dict) else None,
                "zona": z.a_dict() if z else None}
    if lon is None or lat is None:
        raise ValueError("Indique lote_id, o lon y lat.")
    z = datos.zona_en_punto(lon, lat)
    cerca = [resumen_lote(lo) for lo in datos.lotes().values()
             if lo.centro and abs(lo.centro[0] - lon) < 0.01 and abs(lo.centro[1] - lat) < 0.01]
    return {"punto": {"lon": lon, "lat": lat}, "zona": z.a_dict() if z else None, "lotes_cercanos": cerca,
            "nota": None if z else "El punto no cae en ninguna zona de los planes reguladores cargados."}


# --------------------------------------------------------------------------- motor


def evaluar_ids(datos: Datos, vit_id: str, lote_id: str, *, regimen: str = "general",
                emplazamiento: dict[str, Any] | None = None, modo_distanciamiento: str = "por_fachada",
                incluir_verdes: bool = False) -> Evaluacion | EvaluacionAmbos:
    validar_regimen(regimen)
    validar_modo(modo_distanciamiento)
    return evaluar(datos, vit_id, lote_id, regimen=regimen, posicion=posicion_desde(emplazamiento),
                   modo_distanciamiento=modo_distanciamiento, incluir_verdes=incluir_verdes)


def _con_svgs(d: dict[str, Any], ev: Evaluacion, isometrico: bool, contexto: bool = True) -> None:
    from .svg import dibujar_svg

    d["svg"] = dibujar_svg(ev, contexto=contexto)
    if isometrico:
        try:
            d["svg_isometrico"] = dibujar_svg(ev, "isometrica", contexto=contexto)
        except Exception as e:  # la vista 3D es secundaria: si falla, el resultado y la planta igual salen
            d["svg_isometrico"] = None
            d["error_isometrico"] = f"{type(e).__name__}: {e}"


def _regiones_txt(v: Any) -> str | None:
    """«05, 13» → «Región de Valparaíso y Región Metropolitana de Santiago»; None si no hay códigos."""
    cods = [c for c in (normalizar_region(x) for x in str(v or "").split(",")) if c]
    return lista_es([region_oficial(c) for c in cods]) or None


def para_personas(d: Any) -> Any:
    """Los textos para personas de un resultado, con el nombre oficial de cada región en vez del código («la
    región 05» → «la Región de Valparaíso»; ver `formato.nombrar_regiones`). Los campos para máquinas no cambian;
    la fila `cobertura_regional` gana `valor_texto` y `limite_texto` (su `valor` y `limite` siguen siendo códigos)."""
    nombrar_regiones_en(d)
    pendientes = [d]
    while pendientes:
        x = pendientes.pop()
        if isinstance(x, dict):
            if x.get("id") == "cobertura_regional" and "valor" in x:
                x["valor_texto"] = _regiones_txt(x.get("valor"))
                x["limite_texto"] = _regiones_txt(x.get("limite"))
            pendientes.extend(v for k, v in x.items() if k not in ("svg", "svg_isometrico"))
        elif isinstance(x, list):
            pendientes.extend(x)
    return d


def marcar_licitacion(d: dict[str, Any], datos: Any, lote_id: str | None = None) -> dict[str, Any]:
    """Si `datos` es de una licitación (ver `licitacion.datos_para`), agrega el bloque `licitacion` (y si el lote
    está fuera de su región). Sin licitación no toca nada: la respuesta es la de siempre."""
    lic = licitacion_de(datos)
    if lic is not None:
        region = datos.lote(lote_id).region_codigo if lote_id else None
        d["licitacion"] = bloque_resultado(lic, region)
    return d


def resultado(ev: Evaluacion | EvaluacionAmbos, *, con_svg: bool = False, isometrico: bool = True,
              contexto: bool = True, datos: Any = None) -> dict[str, Any]:
    """Resultado JSON; con `con_svg` cada régimen lleva su planta en `svg` y su vista 3D en `svg_isometrico`.
    `contexto` (por omisión sí) dibuja el entorno de OpenStreetMap: cambia solo los SVG, nunca el resultado.
    `datos` de una licitación agrega el bloque `licitacion`."""
    d = ev.a_dict()
    if con_svg:
        if isinstance(ev, EvaluacionAmbos):
            _con_svgs(d["general"], ev.general, isometrico, contexto)
            _con_svgs(d["art_6_2_9"], ev.art_6_2_9, isometrico, contexto)
        else:
            _con_svgs(d, ev, isometrico, contexto)
    if datos is not None:
        v = ev.general.verificacion if isinstance(ev, EvaluacionAmbos) else ev.verificacion
        marcar_licitacion(d, datos, v.lote.id)
    return para_personas(d)


def emplazar_ids(datos: Datos, vit_id: str, lote_id: str, *, regimen: str = "general",
                 emplazamiento: dict[str, Any] | None = None, modo_distanciamiento: str = "por_fachada") -> dict[str, Any]:
    validar_regimen(regimen, permitir_ambos=False)
    validar_modo(modo_distanciamiento)
    vit, lote = datos.vit(vit_id), datos.lote(lote_id)
    e = emplazar(vit, lote, datos.zona_de_lote(lote), datos.normativa(), regimen=regimen,
                 posicion=posicion_desde(emplazamiento), modo_distanciamiento=modo_distanciamiento)
    return e.a_dict()


def complementar_ids(datos: Datos, vit_id: str, lote_id: str, *, regimen: str = "general",
                     incluir_verdes: bool = False) -> dict[str, Any]:
    validar_regimen(regimen, permitir_ambos=False)
    ev = evaluar(datos, vit_id, lote_id, regimen=regimen, incluir_verdes=incluir_verdes)
    assert isinstance(ev, Evaluacion)
    return para_personas(marcar_licitacion({"vit": vit_id, "lote": lote_id, "regimen": regimen,
                                            "veredicto": ev.veredicto, **ev.complementos}, datos, lote_id))


def comparar_lotes(datos: Datos, vit_id: str, lote_ids: list[str] | None = None, *, regimen: str = "general",
                   pesos: dict[str, float] | None = None, modo_distanciamiento: str = "por_fachada") -> dict[str, Any]:
    validar_regimen(regimen)
    validar_modo(modo_distanciamiento)
    res = _comparar(datos, vit_id, lote_ids, regimen=regimen, pesos=pesos, modo_distanciamiento=modo_distanciamiento)
    lic = licitacion_de(datos)
    if lic is not None:  # con licitación, cada fila dice si el lote está en su región: nunca se mezclan callados
        for f in res["filas"]:
            f["region_codigo"] = datos.lote(f["lote"]).region_codigo
            f["fuera_de_region"] = (f["region_codigo"] != lic.region) if lic.region else None
        marcar_licitacion(res, datos)
    return para_personas(res)


def buscar_zonas(datos: Datos, vit_id: str, **kw: Any) -> dict[str, Any]:
    validar_regimen(kw.get("regimen", "general"))
    return para_personas(_buscar_zonas(datos, vit_id, **kw))


def svg_ids(datos: Datos, vit_id: str, lote_id: str, *, regimen: str = "general",
            emplazamiento: dict[str, Any] | None = None, modo_distanciamiento: str = "por_fachada",
            vista: str = "planta", contexto: bool = True) -> str:
    """SVG de un régimen: `vista` «planta» (planta + cortes + chequeos) o «isometrica» (vista 3D). `contexto`:
    con (por omisión) o sin el entorno de OpenStreetMap; es solo visual."""
    from .svg import VISTAS, dibujar_svg

    validar_regimen(regimen, permitir_ambos=False)
    if vista not in VISTAS:
        raise ValueError(f"Vista desconocida «{vista}»: use {' o '.join(VISTAS)}.")
    return dibujar_svg(evaluar_ids(datos, vit_id, lote_id, regimen=regimen, emplazamiento=emplazamiento,
                                   modo_distanciamiento=modo_distanciamiento), vista, contexto=contexto)


def dxf_ids(datos: Datos, vit_id: str, lote_id: str, *, regimen: str = "general",
            emplazamiento: dict[str, Any] | None = None, modo_distanciamiento: str = "por_fachada") -> bytes:
    from .dxf import dxf_bytes

    validar_regimen(regimen, permitir_ambos=False)
    return dxf_bytes(evaluar_ids(datos, vit_id, lote_id, regimen=regimen, emplazamiento=emplazamiento,
                                 modo_distanciamiento=modo_distanciamiento))


# --------------------------------------------------------------------------- sugerir emplazamientos

ORDEN_SUGERENCIA = {"cabe": 0, "cabe_con_complementos": 1, "cabe_sujeto_a_confirmacion": 2, "faltan_datos": 3}
UBICACION_TXT = {
    "adelante_centrada": "Pegada a la línea de antejardín y centrada",
    "al_fondo": "Al fondo del lote (deja más espacio adelante)",
    "a_la_izquierda": "Adelante y lo más a la izquierda posible (mirando desde la calle)",
    "a_la_derecha": "Adelante y lo más a la derecha posible (mirando desde la calle)",
    "adosada": "Adosada al deslinde (muro sin ventanas pegado al vecino)",
    "al_centro": "Al centro del área libre",
}
ORDEN_UBICACION = list(UBICACION_TXT)
ORDEN_GIRO = {0: 0, 90: 1, 270: 2, 180: 3}


def _giro_txt(rot_rel: float) -> str:
    r = round(rot_rel) % 360
    if r == 0:
        return "con la fachada principal hacia la calle"
    if r == 180:
        return "dada vuelta: la fachada de atrás hacia la calle"
    if r in (90, 270):
        return f"girada {r}°: un costado hacia la calle"
    return f"girada {r}° respecto del frente"


def sugerir_emplazamientos(datos: Datos, vit_id: str, lote_id: str, *, regimen: str = "general", n: int = 5,
                           modo_distanciamiento: str = "por_fachada") -> dict[str, Any]:
    """Ver `_sugerir`. Con `regimen="ambos"` devuelve una lista por régimen."""
    validar_regimen(regimen)
    if regimen == "ambos":
        g, a = (_sugerir(datos, vit_id, lote_id, regimen=r, n=n, modo_distanciamiento=modo_distanciamiento)
                for r in REGIMENES)
        res = {"vit": vit_id, "lote": lote_id, "regimen": "ambos", "general": g, "art_6_2_9": a}
    else:
        res = _sugerir(datos, vit_id, lote_id, regimen=regimen, n=n, modo_distanciamiento=modo_distanciamiento)
    return para_personas(marcar_licitacion(res, datos, lote_id))


def _sugerir(datos: Datos, vit_id: str, lote_id: str, *, regimen: str = "general", n: int = 5,
             modo_distanciamiento: str = "por_fachada") -> dict[str, Any]:
    """Hasta `n` posiciones distintas donde la VIT cabe en el lote, verificadas una por una y ordenadas:
    primero el mejor veredicto, luego menos cosas por confirmar, luego más patio libre, luego la
    posición más simple (pegada al antejardín, sin girar). Cada una trae `emplazamiento` {x, y,
    rotacion_grados} para volver a pedirla a /verificar."""
    from .emplazar import candidatas
    from .motor import evaluar_objetos
    from .verificar import patio_libre

    validar_regimen(regimen, permitir_ambos=False)
    validar_modo(modo_distanciamiento)
    if not isinstance(n, int) or n < 1:
        raise ValueError("n debe ser un entero mayor o igual a 1.")
    n = min(n, 20)
    vit, lote = datos.vit(vit_id), datos.lote(lote_id)
    zona, nv = datos.zona_de_lote(lote), datos.normativa()
    auto = evaluar_objetos(datos, vit, lote, zona, regimen=regimen, modo_distanciamiento=modo_distanciamiento)
    vistos: set[tuple[float, float, float]] = set()
    evaluadas = []
    for c in candidatas(vit, lote, zona, nv, regimen=regimen, modo_distanciamiento=modo_distanciamiento):
        clave = (round(c.posicion.x, 2), round(c.posicion.y, 2), round(c.posicion.rotacion_grados, 1))
        if clave in vistos:
            continue
        vistos.add(clave)
        ev = evaluar_objetos(datos, vit, lote, zona, regimen=regimen, posicion=c.posicion,
                             modo_distanciamiento=modo_distanciamiento)
        if ev.veredicto not in ORDEN_SUGERENCIA:
            continue
        v = ev.verificacion
        dudas = [x.id for x in [*v.chequeos, *v.condiciones] if x.estado == "por_confirmar"]
        patio = patio_libre(v.emplazamiento)["patio_m2"]
        clave_orden = (ORDEN_SUGERENCIA[ev.veredicto], len(dudas), ORDEN_UBICACION.index(c.ubicacion),
                       ORDEN_GIRO.get(round(c.rotacion_respecto_frente_grados) % 360, 9), -round(patio, 1))
        evaluadas.append((clave_orden, c, ev, dudas, patio))
    evaluadas.sort(key=lambda x: x[0])
    elegidas: list[tuple] = []
    for item in evaluadas:
        h, rot = item[2].verificacion.emplazamiento.huella, round(item[1].rotacion_respecto_frente_grados) % 360

        def parecida(o) -> bool:
            comun = h.intersection(o[2].verificacion.emplazamiento.huella).area
            misma_rot = round(o[1].rotacion_respecto_frente_grados) % 360 == rot
            return comun > (0.5 if misma_rot else 0.9) * h.area

        if any(parecida(o) for o in elegidas):
            continue  # casi la misma posición que otra ya elegida
        elegidas.append(item)
        if len(elegidas) >= n:
            break
    sugerencias = []
    for i, (_, c, ev, dudas, patio) in enumerate(elegidas, 1):
        e = ev.verificacion.emplazamiento
        sugerencias.append({
            "rango": i,
            # 6 decimales (1 µm): pedida de vuelta a /verificar da lo mismo (la tolerancia del motor es 0,01 mm)
            "emplazamiento": {"x": round(c.posicion.x, 6) + 0.0, "y": round(c.posicion.y, 6) + 0.0,
                              "rotacion_grados": round(c.posicion.rotacion_grados, 6) + 0.0},
            "rotacion_respecto_frente_grados": round(c.rotacion_respecto_frente_grados, 4) + 0.0,
            "ubicacion": c.ubicacion,
            "descripcion": f"{UBICACION_TXT[c.ubicacion]}, {_giro_txt(c.rotacion_respecto_frente_grados)}.",
            "veredicto": ev.veredicto,
            "por_confirmar": dudas,
            "patio_m2": round(patio, 2),
            "retiros_m": e.retiros_m(),
            "adosada": bool(e.adosamientos()),
            "respeta_rasantes": c.con_rasante,
            "huella": e.a_dict()["huella"],
        })
    nota = None
    if not sugerencias:
        malos = [x.titulo for x in auto.verificacion.chequeos if x.estado == "no_cumple"]
        nota = (f"No hay ninguna posición donde la VIT quepa en este lote con el régimen {regimen}"
                + (f": falla {', '.join(m.lower() for m in malos)}" if malos else "") + ".")
    return {
        "vit": vit_id, "lote": lote_id, "regimen": regimen, "modo_distanciamiento": modo_distanciamiento,
        "veredicto_automatico": auto.veredicto,
        "revisadas": len(vistos), "sugerencias": sugerencias, "nota": nota,
    }


def nombre_archivo(vit_id: str, lote_id: str, regimen: str, ext: str) -> str:
    return f"{vit_id}__{lote_id}__{regimen}.{ext}"


def guardar(contenido: str | bytes, carpeta: str | Path, nombre: str) -> Path:
    ruta = Path(carpeta).expanduser() / nombre
    ruta.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(contenido, bytes):
        ruta.write_bytes(contenido)
    else:
        ruta.write_text(contenido, encoding="utf-8")
    return ruta.resolve()


# --------------------------------------------------------------------------- proyectos: 3D y materiales

def proyectos() -> dict[str, Any]:
    """Los proyectos con juego de planos y presupuesto (hoy, los dos ficticios del paquete de la Hack 2026 CChC)."""
    from .proyectos import cargar_proyecto, listar_proyectos

    return {"proyectos": [cargar_proyecto(i).ficha() for i in listar_proyectos()]}


def _proyecto(proyecto_id: str):
    from .proyectos import cargar_proyecto

    return cargar_proyecto(proyecto_id)


def modelo_3d(proyecto_id: str, *, geometria: bool = True) -> dict[str, Any]:
    """El edificio levantado desde los planos. Sin `geometria` devuelve solo el resumen (niveles, materiales con su
    cantidad, supuestos), que es lo que le sirve a un agente; con ella, todas las piezas (para dibujarlo)."""
    from . import modelo3d

    modelo = modelo3d.construir(_proyecto(proyecto_id))
    if geometria:
        return modelo
    return {
        "proyecto": modelo["proyecto"], "unidades": modelo["unidades"], "caja": modelo["caja"],
        "niveles": [{k: n[k] for k in ("id", "nombre", "npt", "tipo", "planta", "alto")} for n in modelo["niveles"]],
        "piezas_por_planta": {k: len(v) for k, v in modelo["plantas"].items()},
        "materiales": modelo3d.cubicar(modelo), "supuestos": modelo["supuestos"], "avisos": modelo["avisos"],
    }


def cubicacion(proyecto_id: str) -> dict[str, Any]:
    """Planos contra presupuesto: parámetros medidos, partidas recalculadas y materiales valorizados."""
    from . import modelo3d

    return modelo3d.comparar(_proyecto(proyecto_id))


def visor_3d(proyecto_id: str, *, three_url: str | None = None) -> str:
    from .visor3d import generar_visor

    return generar_visor(_proyecto(proyecto_id), three_url=three_url)


def dxf_3d(proyecto_id: str, *, vista: str = "3d") -> str:
    from .dxf3d import dxf_3d_texto

    return dxf_3d_texto(_proyecto(proyecto_id), vista=vista)


# --------------------------------------------------------------------------- Cady: el detalle y sus alternativas

def detalles(proyecto_id: str) -> dict[str, Any]:
    """Los detalles constructivos del proyecto: lo que trae hoy y sus alternativas más económicas o más ecológicas,
    cada una con lo que gana, lo que cuesta, lo que arrastra y su fuente. Sin fuente, no se muestra."""
    from .detalles import detalles_de

    return detalles_de(_proyecto(proyecto_id))


def pagina_detalles(proyecto_id: str | None = None, *, base_api: str = "", volver: str | None = None) -> str:
    from .pagina_detalles import generar_pagina
    from .proyectos import listar_proyectos

    return generar_pagina(_proyecto(proyecto_id or listar_proyectos()[0]), base_api=base_api, volver=volver)
