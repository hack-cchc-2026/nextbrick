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
    GET  /demo                      galería HTML de todas las VIT × lotes (pide los planos a esta API)
    GET  /recorrido                 recorrido guiado y animado (HTML autocontenido, ?paso=N)

`licitacion` (id del estudio, pasos 01–06) y `preset` (criterio de pesos, por omisión «equilibrado»): con ellos el
pedido usa la región, la UF, los pesos y los precios de ESA licitación (ver `licitacion.py`) y la respuesta trae un
bloque `licitacion`. Sin `licitacion` todo es como antes (y `preset` solo no hace nada). Licitación desconocida → 404.

Este módulo no importa `mcp` ni escribe a disco; el DXF, los SVG y la galería se importan al usarse.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, Field

from . import licitacion as L
from . import servicios as S
from .datos import ErrorDatos, cargar_datos

router = APIRouter(tags=["cad"])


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
        raise HTTPException(status_code=404, detail=e.args[0] if e.args else str(e)) from e
    except ErrorDatos as e:
        raise HTTPException(status_code=500, detail=f"Datos con forma inesperada: {e}") from e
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
        raise HTTPException(status_code=422, detail="Falta el parámetro licitacion (el id de la licitación del estudio).")
    return _llamar(L.inicio, cargar_datos(), licitacion, preset, vit=vit, regimen=regimen)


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


@router.get("/casos")
def get_casos() -> dict[str, Any]:
    """Cada caso real (calculado a mano) con su veredicto esperado y el del motor: OK / DIFIERE / ERROR."""
    from .casos import correr_casos

    try:
        return _llamar(correr_casos, cargar_datos())
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e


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
