"""API HTTP (FastAPI) para la web: un `APIRouter` sin prefijo, que la app monta en /api/cad.

    from nextbrick_cad.api import router
    app.include_router(router, prefix="/api/cad")

Requiere el extra `api` (`uv sync --extra api`). Nada se escribe a disco: el SVG viaja como texto
dentro del JSON y el DXF como descarga. Los datos se leen de NEXTBRICK_CAD_DATA (o cad/data).

    GET  /vit                       VIT disponibles
    GET  /lotes                     lotes disponibles
    GET  /lotes/{id}                un lote con su zona
    POST /verificar                 {vit, lote, emplazamiento?, regimen?, ...} → resultado + svg + svg_isometrico
    POST /emplazar/sugerir          {vit, lote, regimen?, n?} → hasta n posiciones válidas, ordenadas
    POST /comparar                  {vit, lotes?, regimen?, pesos?} → filas ordenadas
    GET  /zonas/buscar?vit=&...     búsqueda inversa de zonas
    GET  /svg?vit=&lote=&regimen=&vista=   el SVG solo (image/svg+xml), para un <img>
    GET  /dxf?vit=&lote=&regimen=   descarga del DXF
    GET  /casos                     casos reales calculados a mano contra el motor
    GET  /demo                      galería HTML de todas las VIT × lotes (pide los planos a esta API)
    GET  /recorrido                 recorrido guiado y animado (HTML autocontenido, ?paso=N)

Este módulo no importa `mcp` ni escribe a disco; el DXF, los SVG y la galería se importan al usarse.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, Field

from . import servicios as S
from .datos import ErrorDatos, cargar_datos

router = APIRouter(tags=["cad"])


class Emplazamiento(BaseModel):
    x: float = Field(description="x del (0,0) de la huella de la VIT en el lote, en metros")
    y: float = Field(description="y del (0,0) de la huella de la VIT en el lote, en metros")
    rotacion_grados: float = Field(0.0, description="giro antihorario de la huella, en grados")


class PedidoVerificar(BaseModel):
    vit: str
    lote: str
    emplazamiento: Emplazamiento | None = None
    regimen: str = Field("general", description="general | art_6_2_9 | ambos")
    modo_distanciamiento: str = "por_fachada"
    incluir_verdes: bool = False
    svg: bool = Field(True, description="incluir el plano SVG regenerado en la respuesta")
    isometrico: bool = Field(True, description="con svg: incluir también la vista 3D en `svg_isometrico`")
    contexto: bool = Field(True, description="con svg: dibujar el entorno de OpenStreetMap (solo visual)")


class PedidoSugerir(BaseModel):
    vit: str
    lote: str
    regimen: str = Field("general", description="general | art_6_2_9 | ambos")
    n: int = Field(5, ge=1, le=20, description="cuántas posiciones distintas devolver, como máximo")
    modo_distanciamiento: str = "por_fachada"


class PedidoComparar(BaseModel):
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


@router.get("/vit")
def get_vit() -> list[dict[str, Any]]:
    return _llamar(S.listar_vit, cargar_datos())


@router.get("/lotes")
def get_lotes() -> list[dict[str, Any]]:
    return _llamar(S.listar_lotes, cargar_datos())


@router.get("/lotes/{lote_id}")
def get_lote(lote_id: str) -> dict[str, Any]:
    return _llamar(S.buscar_lote, cargar_datos(), lote_id)


@router.post("/verificar")
def post_verificar(p: PedidoVerificar) -> dict[str, Any]:
    """Resultado del motor y, en la misma respuesta, el SVG regenerado (`svg`; con «ambos», uno por régimen)."""
    ev = _llamar(S.evaluar_ids, cargar_datos(), p.vit, p.lote, regimen=p.regimen, emplazamiento=_emp(p.emplazamiento),
                 modo_distanciamiento=p.modo_distanciamiento, incluir_verdes=p.incluir_verdes)
    return S.resultado(ev, con_svg=p.svg, isometrico=p.isometrico, contexto=p.contexto)


@router.post("/emplazar/sugerir")
def post_sugerir(p: PedidoSugerir) -> dict[str, Any]:
    """Posiciones distintas donde la VIT cabe, verificadas y ordenadas; cada una trae su `emplazamiento`
    para pedirla a /verificar."""
    return _llamar(S.sugerir_emplazamientos, cargar_datos(), p.vit, p.lote, regimen=p.regimen, n=p.n,
                   modo_distanciamiento=p.modo_distanciamiento)


@router.post("/comparar")
def post_comparar(p: PedidoComparar) -> dict[str, Any]:
    return _llamar(S.comparar_lotes, cargar_datos(), p.vit, p.lotes, regimen=p.regimen, pesos=p.pesos,
                   modo_distanciamiento=p.modo_distanciamiento)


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
) -> Response:
    emp = {"x": x, "y": y, "rotacion_grados": rotacion_grados} if x is not None and y is not None else None
    contenido = _llamar(S.dxf_ids, cargar_datos(), vit, lote, regimen=regimen, emplazamiento=emp)
    nombre = S.nombre_archivo(vit, lote, regimen, "dxf")
    return Response(content=contenido, media_type="application/dxf",
                    headers={"Content-Disposition": f'attachment; filename="{nombre}"'})


@router.get("/svg")
def get_svg(
    vit: str, lote: str, regimen: str = Query("general", description="general | art_6_2_9"),
    vista: str = Query("planta", description="planta | isometrica"),
    x: float | None = None, y: float | None = None, rotacion_grados: float = 0.0,
    contexto: bool = Query(True, description="dibujar el entorno de OpenStreetMap (solo visual)"),
) -> Response:
    emp = {"x": x, "y": y, "rotacion_grados": rotacion_grados} if x is not None and y is not None else None
    contenido = _llamar(S.svg_ids, cargar_datos(), vit, lote, regimen=regimen, emplazamiento=emp, vista=vista,
                        contexto=contexto)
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
