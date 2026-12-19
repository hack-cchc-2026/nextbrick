"""API HTTP (FastAPI) para la web: un `APIRouter` sin prefijo, que la app monta en /api/cad.

    from nextbrick_cad.api import router
    app.include_router(router, prefix="/api/cad")

Requiere el extra `api` (`uv sync --extra api`). Nada se escribe a disco: el SVG viaja como texto
dentro del JSON y el DXF como descarga. Los datos se leen de NEXTBRICK_CAD_DATA (o cad/data).

    GET  /vit                       VIT disponibles
    GET  /lotes                     lotes disponibles
    GET  /lotes/{id}                un lote con su zona
    GET  /inicio?licitacion=&preset=   cómo abre Cady para esa licitación (VIT, lotes candidatos, UF, pesos, precios)
    POST /verificar                 {vit, lote, emplazamiento?, regimen?, licitacion?, preset?, ...} → resultado + svg
    POST /emplazar/sugerir          {vit, lote, regimen?, n?, licitacion?, preset?} → hasta n posiciones válidas
    POST /comparar                  {vit, lotes?, regimen?, pesos?, licitacion?, preset?} → filas ordenadas
    GET  /zonas/buscar?vit=&...     búsqueda inversa de zonas
    GET  /svg?vit=&lote=&regimen=&vista=&licitacion=&preset=   el SVG solo (image/svg+xml), para un <img>
    GET  /dxf?vit=&lote=&regimen=&licitacion=&preset=          descarga del DXF
    GET  /casos                     casos reales calculados a mano contra el motor
    GET  /proyectos                 proyectos con juego de planos y presupuesto (ficticios, paquete de la Hack)
    GET  /proyectos/{id}/modelo3d   el edificio levantado desde los planos, con el material de cada pieza
    GET  /proyectos/{id}/cubicacion planos contra presupuesto: parámetros, partidas recalculadas y materiales
    GET  /proyectos/{id}/3d         página 3D (HTML): materiales por capa, corte por piso, Vista 2D / 3D
    GET  /proyectos/{id}/dxf3d      descarga del DXF con la planta y el 3D (capas NB3D-*, una por material)
    GET  /proyectos/{id}/detalles   Cady: los detalles del proyecto y sus alternativas más económicas o ecológicas
    GET  /detalles                  la página de Cady (HTML): ?proyecto=<id>; «Abrir en AutoCAD» abre en 2D
    GET  /demo                      galería HTML de todas las VIT × lotes (pide los planos a esta API)
    GET  /recorrido                 recorrido guiado y animado (HTML autocontenido, ?paso=N)

Errores: `{"detail": "<una frase en español>"}` con 404 (VIT, lote o licitación que no existe; la frase dice cuáles
hay), 422 (pedido inválido) o 500 (datos mal formados). Los 422 de validación (falta un campo, un número que no es
número) traen además `errores`, la lista original de FastAPI, como en el estudio.

`licitacion` (id del estudio, pasos 01–06) y `preset` (criterio de pesos, por omisión «equilibrado»): con ellos el
pedido usa la región, la UF, los pesos y los precios de ESA licitación (ver `licitacion.py`) y la respuesta trae un
bloque `licitacion`. Sin `licitacion` todo es como antes (y `preset` solo no hace nada). Licitación desconocida → 404.

Este módulo no importa `mcp` ni escribe a disco; el DXF, los SVG y la galería se importan al usarse.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Mapping, Sequence
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.routing import APIRoute
from pydantic import BaseModel, Field

from . import licitacion as L
from . import servicios as S
from .datos import ErrorDatos, cargar_datos
from .formato import num_es

# --------------------------------------------------------------------------- errores en español

MAX_LISTA = 8  # en un 404, cuántos ids se nombran antes de decir «y N más»

_ORIGENES = {"body", "query", "path", "header", "cookie"}
_NUMERO, _ENTERO = "debe ser un número", "debe ser un número entero"
_MENSAJES = {
    "missing": lambda c: "es obligatorio",
    "greater_than": lambda c: f"debe ser mayor que {num_es(c.get('gt'), 6)}",
    "greater_than_equal": lambda c: f"debe ser mayor o igual que {num_es(c.get('ge'), 6)}",
    "less_than": lambda c: f"debe ser menor que {num_es(c.get('lt'), 6)}",
    "less_than_equal": lambda c: f"debe ser menor o igual que {num_es(c.get('le'), 6)}",
    "string_type": lambda c: "debe ser texto",
    "int_type": lambda c: _ENTERO, "int_parsing": lambda c: _ENTERO, "int_from_float": lambda c: _ENTERO,
    "float_type": lambda c: _NUMERO, "float_parsing": lambda c: _NUMERO, "finite_number": lambda c: _NUMERO,
    "bool_type": lambda c: "debe ser verdadero o falso", "bool_parsing": lambda c: "debe ser verdadero o falso",
    "list_type": lambda c: "debe ser una lista", "dict_type": lambda c: "debe ser un objeto",
    "model_type": lambda c: "debe ser un objeto", "model_attributes_type": lambda c: "debe ser un objeto",
    "json_invalid": lambda c: "no es un JSON válido", "json_type": lambda c: "no es un JSON válido",
    "extra_forbidden": lambda c: "no es un campo permitido",
    "literal_error": lambda c: f"debe ser uno de: {c.get('expected')}",
    "enum": lambda c: f"debe ser uno de: {c.get('expected')}",
}


def _campo(loc: Sequence[Any]) -> str:
    """("body", "emplazamiento", "x") → «emplazamiento.x»; ("body",) → «cuerpo»."""
    texto = ""
    for p in list(loc[1:] if loc and loc[0] in _ORIGENES else loc):
        texto += f"[{p}]" if isinstance(p, int) else (f".{p}" if texto else str(p))
    return texto or "cuerpo"


def texto_errores(errores: Sequence[Mapping[str, Any]]) -> str:
    """Los errores de validación en una línea en español, como el estudio: «campo: problema; campo: problema»."""
    if not errores:
        return "Datos inválidos."
    partes = []
    for e in errores:
        armar = _MENSAJES.get(str(e.get("type", "")))
        msg = armar(e.get("ctx") or {}) if armar else str(e.get("msg", "valor inválido")).removeprefix("Value error, ")
        campo = "cuerpo" if e.get("type") == "json_invalid" else _campo(e.get("loc") or ())
        partes.append(f"{campo}: {msg}")
    return "; ".join(partes)


class _RutaEnEspanol(APIRoute):
    """Un 422 de validación con `detail` en español (una línea) y la lista original de FastAPI en `errores`, como
    las rutas del estudio. Va en la ruta misma: vale igual con este router montado en la app raíz o solo."""

    def get_route_handler(self):
        original = super().get_route_handler()

        async def manejar(request: Request):
            try:
                return await original(request)
            except RequestValidationError as exc:
                errores = list(exc.errors())
                return JSONResponse(status_code=422, content={"detail": texto_errores(errores),
                                                              "errores": jsonable_encoder(errores)})

        return manejar


def _lista_corta(ids: Sequence[str]) -> str:
    """«a, b y c»; con más de MAX_LISTA, los primeros y «y N más»."""
    ids = [str(i) for i in ids]
    if len(ids) > MAX_LISTA:
        return f"{', '.join(ids[:MAX_LISTA])} y {len(ids) - MAX_LISTA} más"
    return ", ".join(ids[:-1]) + (" y " if len(ids) > 1 else "") + ids[-1] if ids else "ninguna"


_NO_EXISTE = re.compile(r"No existe (la VIT|el lote) (['\"])(?P<id>.*?)\2\. Disponibles: (?P<lista>\[.*\])\s*$", re.S)


def frase_404(e: KeyError) -> str:
    """El mensaje de un id desconocido como una frase: «No existe la vivienda tipo «x». Las que hay: a, b y c.»
    (los datos lo traen con la lista de Python; aquí se dice en palabras, y la lista se corta si es larga)."""
    msg = str(e.args[0]) if e.args else str(e)
    m = _NO_EXISTE.match(msg)
    if m:
        try:
            ids = [str(x) for x in ast.literal_eval(m.group("lista"))]
        except (ValueError, SyntaxError):
            ids = []
        vit = m.group(1) == "la VIT"
        que = f"la vivienda tipo «{m.group('id')}»" if vit else f"el lote «{m.group('id')}»"
        hay = (f" {'Las' if vit else 'Los'} que hay: {_lista_corta(ids)}." if ids
               else f" No hay {'viviendas tipo cargadas' if vit else 'lotes cargados'}.")
        return f"No existe {que}.{hay}"
    if " " not in msg.strip():  # un KeyError pelado («'x'»): se dice qué no se encontró
        return f"No encontré «{msg.strip(chr(39) + chr(34))}»."
    return msg


router = APIRouter(tags=["cad"], route_class=_RutaEnEspanol)


class Emplazamiento(BaseModel):
    x: float = Field(description="x del (0,0) de la huella de la VIT en el lote, en metros")
    y: float = Field(description="y del (0,0) de la huella de la VIT en el lote, en metros")
    rotacion_grados: float = Field(0.0, description="giro antihorario de la huella, en grados")


_LIC = "id de la licitación del estudio (pasos 01–06): usa su región, UF, pesos y precios; sin ella, lo de siempre"
_PRESET = "criterio de los pesos del mandante en el estudio (equilibrado, precio, cumplimiento); solo con licitacion"


class ConLicitacion(BaseModel):
    licitacion: str | None = Field(None, description=_LIC)
    preset: str | None = Field(None, description=_PRESET)


class PedidoVerificar(ConLicitacion):
    vit: str
    lote: str
    emplazamiento: Emplazamiento | None = None
    regimen: str = Field("general", description="general | art_6_2_9 | ambos")
    modo_distanciamiento: str = "por_fachada"
    incluir_verdes: bool = False
    svg: bool = Field(True, description="incluir el plano SVG regenerado en la respuesta")
    isometrico: bool = Field(True, description="con svg: incluir también la vista 3D en `svg_isometrico`")
    contexto: bool = Field(True, description="con svg: dibujar el entorno de OpenStreetMap (solo visual)")


class PedidoSugerir(ConLicitacion):
    vit: str
    lote: str
    regimen: str = Field("general", description="general | art_6_2_9 | ambos")
    n: int = Field(5, ge=1, le=20, description="cuántas posiciones distintas devolver, como máximo")
    modo_distanciamiento: str = "por_fachada"


class PedidoComparar(ConLicitacion):
    vit: str
    lotes: list[str] | None = None
    regimen: str = "general"
    pesos: dict[str, float] | None = None
    modo_distanciamiento: str = "por_fachada"


def _llamar(fn, *args, **kw):
    """Traduce los errores del motor a HTTP: id desconocido → 404; pedido inválido → 422; datos mal formados → 500."""
    try:
        return fn(*args, **kw)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=frase_404(e)) from e
    except ErrorDatos as e:
        raise HTTPException(status_code=500, detail=f"Los datos cargados tienen una forma que no esperaba: {e}") from e
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e


def _emp(e: Emplazamiento | None) -> dict[str, Any] | None:
    return e.model_dump() if e else None


def _datos(licitacion: str | None = None, preset: str | None = None):
    """Los datos de siempre o, con `licitacion`, los de esa licitación (404 si el estudio no la conoce)."""
    return _llamar(L.datos_para, cargar_datos(), licitacion, preset)


@router.get("/vit")
def get_vit() -> list[dict[str, Any]]:
    return _llamar(S.listar_vit, cargar_datos())


@router.get("/lotes")
def get_lotes() -> list[dict[str, Any]]:
    return _llamar(S.listar_lotes, cargar_datos())


@router.get("/lotes/{lote_id}")
def get_lote(lote_id: str) -> dict[str, Any]:
    return _llamar(S.buscar_lote, cargar_datos(), lote_id)


@router.get("/inicio")
def get_inicio(
    licitacion: str | None = Query(None, description=_LIC), preset: str | None = Query(None, description=_PRESET),
    vit: str | None = Query(None, description="VIT para ordenar los lotes (por omisión, la que propone Cady)"),
    regimen: str = Query("general", description="general | art_6_2_9 | ambos (para ordenar los lotes)"),
) -> dict[str, Any]:
    """Cómo abre Cady para esa licitación, todo con datos reales: la licitación (y si está adjudicada y a quién),
    la VIT propuesta, los lotes candidatos de su región ordenados, la UF y los pesos que se usarán, y cuántos
    precios son reales y cuántos de ejemplo. Lee de nuevo cada vez (la adjudicación pudo cambiar recién)."""
    if not licitacion:
        raise HTTPException(status_code=422, detail="Falta el parámetro licitacion (el id de la licitación del estudio): "
                                                    "sin él no sé qué licitación abrir.")
    return _llamar(L.inicio, cargar_datos(), licitacion, preset, vit=vit, regimen=regimen)


@router.get("/vista-demo", summary="Los cruces vivienda–lote con todos sus datos: dicen «cabe» o «no cabe»")
def get_vista_demo(
    regimen: str = Query("general", description="«general» o «art_6_2_9»."),
    solo_reales: bool = Query(False, description="Sin los lotes de ejemplo (ficticios)."),
    con_complementos: bool = Query(True, description="Incluye los «cabe con complementos»."),
) -> dict[str, Any]:
    return _llamar(S.vista_demo, cargar_datos(), regimen=regimen, solo_reales=solo_reales,
                   con_complementos=con_complementos)


@router.post("/verificar")
def post_verificar(p: PedidoVerificar) -> dict[str, Any]:
    """Resultado del motor y, en la misma respuesta, el SVG regenerado (`svg`; con «ambos», uno por régimen)."""
    datos = _datos(p.licitacion, p.preset)
    ev = _llamar(S.evaluar_ids, datos, p.vit, p.lote, regimen=p.regimen, emplazamiento=_emp(p.emplazamiento),
                 modo_distanciamiento=p.modo_distanciamiento, incluir_verdes=p.incluir_verdes)
    return S.resultado(ev, con_svg=p.svg, isometrico=p.isometrico, contexto=p.contexto, datos=datos)


@router.post("/emplazar/sugerir")
def post_sugerir(p: PedidoSugerir) -> dict[str, Any]:
    """Posiciones distintas donde la VIT cabe, verificadas y ordenadas; cada una trae su `emplazamiento`
    para pedirla a /verificar."""
    return _llamar(S.sugerir_emplazamientos, _datos(p.licitacion, p.preset), p.vit, p.lote, regimen=p.regimen, n=p.n,
                   modo_distanciamiento=p.modo_distanciamiento)


@router.post("/comparar")
def post_comparar(p: PedidoComparar) -> dict[str, Any]:
    return _llamar(S.comparar_lotes, _datos(p.licitacion, p.preset), p.vit, p.lotes, regimen=p.regimen,
                   pesos=p.pesos, modo_distanciamiento=p.modo_distanciamiento)


@router.get("/zonas/buscar")
def get_buscar_zonas(
    vit: str, regimen: str = "general", superficie_m2: float | None = None, frente_m: float | None = None,
    fondo_m: float | None = None, ancho_calle_m: float | None = None, comuna: str | None = None,
    incluir_no_cabe: bool = False,
) -> dict[str, Any]:
    return _llamar(S.buscar_zonas, cargar_datos(), vit, regimen=regimen, superficie_m2=superficie_m2,
                   frente_m=frente_m, fondo_m=fondo_m, ancho_calle_m=ancho_calle_m, comuna=comuna,
                   incluir_no_cabe=incluir_no_cabe)


@router.get("/dxf")
def get_dxf(
    vit: str, lote: str, regimen: str = Query("general", description="general | art_6_2_9"),
    x: float | None = None, y: float | None = None, rotacion_grados: float = 0.0,
    licitacion: str | None = Query(None, description=_LIC), preset: str | None = Query(None, description=_PRESET),
) -> Response:
    emp = {"x": x, "y": y, "rotacion_grados": rotacion_grados} if x is not None and y is not None else None
    contenido = _llamar(S.dxf_ids, _datos(licitacion, preset), vit, lote, regimen=regimen, emplazamiento=emp)
    nombre = S.nombre_archivo(vit, lote, regimen, "dxf")
    return Response(content=contenido, media_type="application/dxf",
                    headers={"Content-Disposition": f'attachment; filename="{nombre}"'})


@router.get("/svg")
def get_svg(
    vit: str, lote: str, regimen: str = Query("general", description="general | art_6_2_9"),
    vista: str = Query("planta", description="planta | isometrica"),
    x: float | None = None, y: float | None = None, rotacion_grados: float = 0.0,
    contexto: bool = Query(True, description="dibujar el entorno de OpenStreetMap (solo visual)"),
    licitacion: str | None = Query(None, description=_LIC), preset: str | None = Query(None, description=_PRESET),
) -> Response:
    emp = {"x": x, "y": y, "rotacion_grados": rotacion_grados} if x is not None and y is not None else None
    contenido = _llamar(S.svg_ids, _datos(licitacion, preset), vit, lote, regimen=regimen, emplazamiento=emp,
                        vista=vista, contexto=contexto)
    return Response(content=contenido, media_type="image/svg+xml")


@router.get("/proyectos")
def get_proyectos() -> dict[str, Any]:
    """Proyectos con juego de planos y presupuesto (los dos ficticios del paquete de la Hack 2026 CChC)."""
    return _llamar(S.proyectos)


@router.get("/proyectos/{proyecto_id}/modelo3d")
def get_modelo_3d(proyecto_id: str, geometria: bool = Query(True, description="false: solo el resumen, sin las piezas")) -> dict[str, Any]:
    """El edificio levantado desde los planos: materiales, plantas (piezas con z relativa al NPT), niveles y supuestos."""
    return _llamar(S.modelo_3d, proyecto_id, geometria=geometria)


@router.get("/proyectos/{proyecto_id}/cubicacion")
def get_cubicacion(proyecto_id: str) -> dict[str, Any]:
    """Planos contra presupuesto: parámetros medidos, partidas recalculadas y materiales valorizados."""
    return _llamar(S.cubicacion, proyecto_id)


@router.get("/proyectos/{proyecto_id}/3d", response_class=HTMLResponse)
def get_visor_3d(proyecto_id: str, three: str | None = Query(None, description="URL de three.module.min.js; sin ella va dentro de la página o se pide a un CDN")) -> HTMLResponse:
    """Página 3D del proyecto: materiales por capa, corte por piso, Vista 2D / 3D y la comparación con el presupuesto."""
    if three is not None and not re.fullmatch(r"/[A-Za-z0-9_./-]+\.js", three):
        raise HTTPException(status_code=422, detail="«three» debe ser una ruta de este mismo sitio, como /vendor/three.module.min.js.")
    return HTMLResponse(_llamar(S.visor_3d, proyecto_id, three_url=three))


@router.get("/proyectos/{proyecto_id}/dxf3d")
def get_dxf_3d(proyecto_id: str, vista: str = Query("3d", description="3d | 2d: la vista con que abre el dibujo")) -> Response:
    """Descarga del DXF con la planta (capas de origen) y el edificio en 3D (una capa NB3D-* por material)."""
    contenido = _llamar(S.dxf_3d, proyecto_id, vista=vista)
    return Response(content=contenido, media_type="application/dxf",
                    headers={"Content-Disposition": f'attachment; filename="{proyecto_id}-3d.dxf"'})


@router.get("/proyectos/{proyecto_id}/detalles")
def get_detalles(proyecto_id: str) -> dict[str, Any]:
    """Cady: los detalles constructivos del proyecto y sus alternativas más económicas o más ecológicas, con lo que
    gana, lo que cuesta, lo que arrastra y la fuente de cada una. Sin fuente pública verificada, no se muestra."""
    return _llamar(S.detalles, proyecto_id)


@router.get("/detalles", response_class=HTMLResponse)
def get_pagina_detalles(request: Request, proyecto: str | None = Query(None, description="id del proyecto; sin él, el primero"),
                        volver: str | None = Query(None, description="ruta de este mismo sitio para el enlace «Volver»")) -> HTMLResponse:
    """La página de Cady: cada detalle del proyecto con su corte, sus alternativas y «Abrir en AutoCAD» (abre en 2D)."""
    if volver is not None and not re.fullmatch(r"/[A-Za-z0-9_./#?=&%-]*", volver):
        raise HTTPException(status_code=422, detail="«volver» debe ser una ruta de este mismo sitio, como /#/obra/123.")
    base = request.url.path.rsplit("/detalles", 1)[0] or ""
    return HTMLResponse(_llamar(S.pagina_detalles, proyecto, base_api=base, volver=volver))


@router.get("/casos")
def get_casos() -> dict[str, Any]:
    """Cada caso real (calculado a mano) con su veredicto esperado y el del motor: OK / DIFIERE / ERROR."""
    from .casos import correr_casos

    try:
        return _llamar(correr_casos, cargar_datos())
    except FileNotFoundError as e:
        archivo = f" ({e.filename})" if getattr(e, "filename", None) else ""
        raise HTTPException(status_code=404, detail=f"No encuentro el archivo de casos reales{archivo}.") from e


_DEMO: dict[tuple[str, str], str] = {}


@router.get("/demo", response_class=HTMLResponse)
def get_demo(request: Request) -> HTMLResponse:
    """Galería de todas las VIT × lotes con semáforo por régimen; los planos se piden a esta misma API."""
    from .galeria import generar_demo

    base = request.url.path.rsplit("/demo", 1)[0] or ""
    datos = cargar_datos()
    clave = (str(datos.raiz), base)
    if clave not in _DEMO:
        _DEMO[clave] = _llamar(generar_demo, datos, modo="api", base_api=base)
    return HTMLResponse(_DEMO[clave])


_RECORRIDO: dict[tuple[str, str], str] = {}


@router.get("/recorrido", response_class=HTMLResponse)
def get_recorrido(request: Request) -> HTMLResponse:
    """Recorrido guiado: una página autocontenida que anima, paso a paso, resultados reales del motor."""
    from .recorrido import generar_recorrido

    base = request.url.path.rsplit("/recorrido", 1)[0] or ""
    datos = cargar_datos()
    clave = (str(datos.raiz), base)
    if clave not in _RECORRIDO:
        _RECORRIDO[clave] = _llamar(generar_recorrido, datos, modo="api", base_api=base)
    return HTMLResponse(_RECORRIDO[clave])


_MATCH: dict[tuple[str, str], str] = {}


@router.get("/match", response_class=HTMLResponse)
def get_match(request: Request) -> HTMLResponse:
    """¿En qué lote cabe esta casa? Página autocontenida: la VIT, los lotes con su semáforo y el lote elegido con
    planta, 3D, chequeos y el puente de AutoCAD. Mover la casa y «mejor posición» se piden a esta misma API.
    Acepta `?vit=&lote=&regimen=` y `?licitacion=&preset=` (los lee la página)."""
    from .match import generar_match

    base = request.url.path.rsplit("/match", 1)[0] or ""
    datos = cargar_datos()
    clave = (str(datos.raiz), base)
    if clave not in _MATCH:
        _MATCH[clave] = _llamar(generar_match, datos, modo="api", base_api=base)
    return HTMLResponse(_MATCH[clave])
