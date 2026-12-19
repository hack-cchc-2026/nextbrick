"""Servidor MCP «nextbrick-cad» (stdio): el motor de «VIT en el lote» como herramientas para un agente.

    claude mcp add nextbrick-cad -- uv run --directory /ruta/a/cad nextbrick-cad-mcp

Todas las herramientas devuelven JSON. Los planos (SVG y DXF) se escriben en una carpeta
(`carpeta`, o la variable NEXTBRICK_CAD_SALIDA, o ./nextbrick-cad-salida) y se devuelve la ruta.
Los datos se leen de NEXTBRICK_CAD_DATA (por omisión, cad/data junto al paquete).
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

try:  # mcp ≥ 2: la clase se llama MCPServer
    from mcp.server.mcpserver import MCPServer as _Servidor
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Servidor

from . import licitacion as L
from . import servicios as S
from .datos import cargar_datos

INSTRUCCIONES = (
    "Motor de «VIT en el lote»: pone una Vivienda Industrializada Tipo (VIT) aprobada en un lote y revisa si cabe "
    "según el plan regulador de la comuna, la OGUC y las condiciones de aprobación de la VIT. Flujo típico: "
    "listar_vit y listar_lotes (o buscar_lote) → verificar → dibujar_svg / exportar_dxf; para elegir entre lotes, "
    "comparar_lotes; para saber dónde más cabe, buscar_zonas; para proponer dónde ponerla dentro de un lote, "
    "sugerir_emplazamientos; para revisar el motor contra los casos calculados a mano, correr_casos; para una "
    "galería con todas las VIT en todos los lotes, generar_demo. «regimen» puede ser «general» (plan regulador + OGUC), "
    "«art_6_2_9» (densificación predial, viviendas para programas del Estado) o «ambos». Cada chequeo trae una frase "
    "en castellano y su fuente: cítalas tal cual. Los veredictos son: cabe, cabe_con_complementos, "
    "cabe_sujeto_a_confirmacion, faltan_datos y no_cabe. Además del veredicto, lee «titular» (una línea que no esconde "
    "complementos ni datos faltantes), «tambien» y «no_revisado» (lo que el motor no revisa): «cabe» no es «cumple todo». "
    "Para partir de una licitación del estudio (pasos 01–06), llama inicio_licitacion y pasa «licitacion» (y «preset») "
    "a verificar, complementar, comparar_lotes, sugerir_emplazamientos, dibujar_svg y exportar_dxf: así usan la región, "
    "la UF, los pesos y los precios de esa licitación. La licitación no elige la vivienda tipo ni el lote. "
    "Aparte, para un proyecto con juego de planos y presupuesto: listar_proyectos → modelo_3d (el edificio levantado, con "
    "sus materiales) → cubicar_materiales (planos contra presupuesto) → dibujar_3d (página 3D) o exportar_dxf_3d (AutoCAD, "
    "con NB2DMODE y NB3DMODE para cambiar de vista). Esos proyectos son ficticios: dilo al mostrarlos."
)

mcp = _Servidor("nextbrick-cad", instructions=INSTRUCCIONES)

_REG = "régimen: «general» (plan regulador + OGUC, por omisión), «art_6_2_9» (densificación predial) o «ambos»"
_EMP = ("emplazamiento opcional {\"x\", \"y\", \"rotacion_grados\"}: lleva el (0,0) de la huella de la VIT al punto "
        "(x, y) del lote, en metros, girada en grados antihorarios; sin él, el motor busca la mejor posición")


_LIC = ("licitacion opcional: id de la licitación del estudio (pasos 01–06) para usar su región, UF, pesos y precios; "
        "preset: criterio de los pesos (por omisión «equilibrado»)")


def _datos(licitacion: str | None = None, preset: str | None = None):
    return L.datos_para(cargar_datos(), licitacion, preset)


def _carpeta(carpeta: str | None) -> Path:
    return Path(carpeta or os.environ.get("NEXTBRICK_CAD_SALIDA") or (Path.cwd() / "nextbrick-cad-salida"))


@mcp.tool(description="Lista las VIT disponibles: id, nombre, pisos, altura, unidades y medidas de la huella.")
def listar_vit() -> dict[str, Any]:
    return {"vit": S.listar_vit(_datos())}


@mcp.tool(description="Carga la ficha completa de una VIT: huella, fachadas con o sin ventanas, altura y su aprobación (zonas térmicas, sísmica, suelo, regiones).")
def cargar_vit(vit_id: str) -> dict[str, Any]:
    return S.cargar_vit(_datos(), vit_id)


@mcp.tool(description="Lista los lotes cargados: id, comuna, zona del plan regulador, centro (lon, lat), ancho de calle y la historia que se espera de cada uno.")
def listar_lotes() -> dict[str, Any]:
    return {"lotes": S.listar_lotes(_datos())}


@mcp.tool(description="Busca un lote por id (devuelve el lote y su zona con las normas del plan regulador) o, con lon y lat (WGS84), la zona del plan regulador en ese punto y los lotes cercanos.")
def buscar_lote(lote_id: str | None = None, lon: float | None = None, lat: float | None = None) -> dict[str, Any]:
    return S.buscar_lote(_datos(), lote_id, lon, lat)


@mcp.tool(description=f"Pone la VIT en el lote y devuelve dónde quedó: huella, retiros por lado, distancias exigidas por arista y si cabe. {_REG} (aquí sin «ambos»). {_EMP}.")
def emplazar(vit_id: str, lote_id: str, regimen: str = "general", emplazamiento: dict[str, float] | None = None,
             modo_distanciamiento: str = "por_fachada") -> dict[str, Any]:
    return S.emplazar_ids(_datos(), vit_id, lote_id, regimen=regimen, emplazamiento=emplazamiento,
                          modo_distanciamiento=modo_distanciamiento)


@mcp.tool(description=f"Verifica la VIT en el lote: cada chequeo del plan regulador y de la aprobación de la VIT con estado, frase en castellano y fuente; el veredicto; las fichas de complemento y su costo. {_REG}; con «ambos» devuelve los dos y una frase que los compara. {_EMP}. modo_distanciamiento: «por_fachada» (por omisión) o «conservador». {_LIC}.")
def verificar(vit_id: str, lote_id: str, regimen: str = "general", emplazamiento: dict[str, float] | None = None,
              modo_distanciamiento: str = "por_fachada", incluir_verdes: bool = False,
              licitacion: str | None = None, preset: str | None = None) -> dict[str, Any]:
    datos = _datos(licitacion, preset)
    ev = S.evaluar_ids(datos, vit_id, lote_id, regimen=regimen, emplazamiento=emplazamiento,
                       modo_distanciamiento=modo_distanciamiento, incluir_verdes=incluir_verdes)
    return S.resultado(ev, datos=datos)


@mcp.tool(description="Cómo abre Cady para una licitación del estudio (pasos 01–06), con datos reales: la licitación (región, comuna, especialidad, si está adjudicada y a quién), la vivienda tipo propuesta (la licitación no nombra una: se elige aquí), los lotes candidatos de su región ordenados como comparar_lotes (si la región no tiene lotes, lo dice y marca los de otras regiones con fuera_de_region), la UF del día, los pesos del mandante y cuántos precios son reales y cuántos de ejemplo.")
def inicio_licitacion(licitacion: str, preset: str | None = None, vit_id: str | None = None,
                      regimen: str = "general") -> dict[str, Any]:
    return L.inicio(cargar_datos(), licitacion, preset, vit=vit_id, regimen=regimen)


@mcp.tool(description="Lo que el lote le agrega a la VIT: fichas de complemento (térmico, fundación, sanitario) con alternativas, la más barata y su costo con precios históricos. incluir_verdes=true agrega las alternativas más verdes opcionales aunque el lote no las exija.")
def complementar(vit_id: str, lote_id: str, regimen: str = "general", incluir_verdes: bool = False,
                 licitacion: str | None = None, preset: str | None = None) -> dict[str, Any]:
    return S.complementar_ids(_datos(licitacion, preset), vit_id, lote_id, regimen=regimen,
                              incluir_verdes=incluir_verdes)


@mcp.tool(description=f"Compara la misma VIT en varios lotes (todos si no se indican): semáforo, puntaje según los pesos del mandante (o pesos dados, que suman 100) y el motivo de cada falla. {_REG}. {_LIC}; con licitación cada fila dice si el lote está fuera de su región.")
def comparar_lotes(vit_id: str, lote_ids: list[str] | None = None, regimen: str = "general",
                   pesos: dict[str, float] | None = None, licitacion: str | None = None,
                   preset: str | None = None) -> dict[str, Any]:
    return S.comparar_lotes(_datos(licitacion, preset), vit_id, lote_ids, regimen=regimen, pesos=pesos)


@mcp.tool(description="Vista de demo: solo los cruces vivienda–lote que tienen todos sus datos y por eso dicen «cabe» (o «cabe con complementos») o «no cabe». Deja fuera los «faltan datos» y los «sujeto a confirmación», y cuenta cada exclusión con su motivo. regimen: «general» o «art_6_2_9». solo_reales saca los lotes de ejemplo.")
def vista_demo(regimen: str = "general", solo_reales: bool = False, con_complementos: bool = True) -> dict[str, Any]:
    return S.vista_demo(_datos(None, None), regimen=regimen, solo_reales=solo_reales, con_complementos=con_complementos)


@mcp.tool(description=f"Búsqueda inversa: ¿en qué zonas de los planes reguladores cargados cabría la VIT en un lote rectangular de este tamaño? Indique superficie_m2 (proporción 1:2) o frente_m y fondo_m. {_REG}.")
def buscar_zonas(vit_id: str, superficie_m2: float | None = None, frente_m: float | None = None,
                 fondo_m: float | None = None, ancho_calle_m: float | None = None, comuna: str | None = None,
                 regimen: str = "general", incluir_no_cabe: bool = False) -> dict[str, Any]:
    return S.buscar_zonas(_datos(), vit_id, regimen=regimen, superficie_m2=superficie_m2, frente_m=frente_m,
                          fondo_m=fondo_m, ancho_calle_m=ancho_calle_m, comuna=comuna, incluir_no_cabe=incluir_no_cabe)


@mcp.tool(description=f"Dibuja el plano para personas (SVG). vista «planta» (por omisión): planta con norte arriba y la calle abajo, antejardín, distancia a los vecinos, cotas, cortes con rasantes y la lista de chequeos; vista «isometrica»: la vivienda en 3D sobre el lote con el volumen permitido y las rasantes. contexto (por omisión true): dibuja de fondo el entorno de OpenStreetMap (calles con nombre, edificios vecinos); es solo visual y no cambia ningún chequeo; en los lotes ficticios la ubicación es ilustrativa y el dibujo lo dice. Lo escribe en `carpeta` y devuelve la ruta. {_REG} (sin «ambos»). {_EMP}.")
def dibujar_svg(vit_id: str, lote_id: str, regimen: str = "general", emplazamiento: dict[str, float] | None = None,
                carpeta: str | None = None, vista: str = "planta", contexto: bool = True,
                licitacion: str | None = None, preset: str | None = None) -> dict[str, Any]:
    svg = S.svg_ids(_datos(licitacion, preset), vit_id, lote_id, regimen=regimen, emplazamiento=emplazamiento, vista=vista,
                    contexto=contexto)
    nombre = S.nombre_archivo(vit_id, lote_id, regimen, "svg")
    if vista != "planta":
        nombre = nombre.removesuffix(".svg") + f"-{vista}.svg"
    ruta = S.guardar(svg, _carpeta(carpeta), nombre)
    return {"ruta": str(ruta), "vista": vista, "bytes": len(svg.encode("utf-8"))}


@mcp.tool(description=f"Propone dónde poner la VIT dentro del lote: hasta n posiciones distintas (adelante, al fondo, a un lado, adosada; con giros de 0°, 90°, 180° y 270°), ordenadas de la mejor a la peor, cada una con su veredicto, retiros y patio. Nunca propone una posición que deje la vivienda fuera del lote; si no cabe en ninguna, la lista viene vacía y «nota» dice por qué. {_REG}.")
def sugerir_emplazamientos(vit_id: str, lote_id: str, regimen: str = "general", n: int = 5,
                           modo_distanciamiento: str = "por_fachada", licitacion: str | None = None,
                           preset: str | None = None) -> dict[str, Any]:
    return S.sugerir_emplazamientos(_datos(licitacion, preset), vit_id, lote_id, regimen=regimen, n=n,
                                    modo_distanciamiento=modo_distanciamiento)


@mcp.tool(description="Arma la galería de demostración: un HTML con cada VIT en cada lote (dos semáforos por casilla, norma general y art. 6.2.9), el detalle con planta, vista 3D y frases, y los DXF para descargar. Lo escribe en `carpeta` (index.html + dxf/) y devuelve la ruta para abrirla en el navegador.")
def generar_demo(carpeta: str | None = None) -> dict[str, Any]:
    from .galeria import generar_demo as _generar_demo

    salida = _carpeta(carpeta) / "demo"
    html = _generar_demo(_datos(), salida)
    return {"ruta": str(salida / "index.html"), "bytes": len(html.encode("utf-8")),
            "dxf": len(list((salida / "dxf").glob("*.dxf"))) if (salida / "dxf").exists() else 0}


@mcp.tool(description="Corre los casos reales calculados a mano (cad/data/casos/casos-reales.json) contra el motor y devuelve, caso por caso, si coincide (OK), en qué difiere (DIFIERE, con la cifra esperada y la del motor) o si falló (ERROR). caso_id opcional para correr uno solo.")
def correr_casos(caso_id: str | None = None) -> dict[str, Any]:
    from .casos import correr_casos as _correr

    res = _correr(_datos(), ids=[caso_id] if caso_id else None)
    if caso_id is not None and not res["casos"]:
        raise ValueError(f"No existe el caso {caso_id!r}.")
    return S.a_json(res)


@mcp.tool(description=f"Exporta el plano para CAD (DXF R2010, metros) con capas NB-LOTE, NB-ANTEJARDIN, NB-DISTANCIAMIENTO, NB-RASANTE, NB-HUELLA, NB-FALLA, NB-COTA y NB-NOTA. Lo escribe en `carpeta` y devuelve la ruta. {_REG} (sin «ambos»). {_EMP}.")
def exportar_dxf(vit_id: str, lote_id: str, regimen: str = "general", emplazamiento: dict[str, float] | None = None,
                 carpeta: str | None = None, licitacion: str | None = None, preset: str | None = None) -> dict[str, Any]:
    dxf = S.dxf_ids(_datos(licitacion, preset), vit_id, lote_id, regimen=regimen, emplazamiento=emplazamiento)
    ruta = S.guardar(dxf, _carpeta(carpeta), S.nombre_archivo(vit_id, lote_id, regimen, "dxf"))
    return {"ruta": str(ruta), "bytes": len(dxf)}


@mcp.tool(description="Vuelve a verificar un DXF editado en CAD: lee el lote (capa NB-LOTE) y la huella movida (capa NB-HUELLA) y repite todos los chequeos con la huella donde quedó. La VIT, el lote y el régimen salen de los metadatos del DXF si no se indican.")
def verificar_dxf(ruta: str, vit_id: str | None = None, lote_id: str | None = None,
                  regimen: str | None = None) -> dict[str, Any]:
    from .dxf import verificar_dxf as _verificar_dxf

    if regimen is not None:
        S.validar_regimen(regimen, permitir_ambos=False)
    ev = _verificar_dxf(_datos(), Path(ruta).expanduser(), vit_id=vit_id, lote_id=lote_id, regimen=regimen)
    return S.resultado(ev)


# --------------------------------------------------------------------------- proyectos: 3D y materiales

@mcp.tool(description="Lista los proyectos que traen juego de planos DXF y presupuesto: id, nombre, comuna, tipología, total del presupuesto y sus planos. Hoy son los dos proyectos FICTICIOS del paquete de datos de la Hack 2026 CChC.")
def listar_proyectos() -> dict[str, Any]:
    return S.proyectos()


@mcp.tool(description="Levanta el edificio de un proyecto a 3D desde sus planos (planta tipo, corte, estructura, sanitario, eléctrico y subterráneo) y devuelve el resumen: niveles con su NPT, cada material con su cantidad (m³ de hormigón, m² de tabique y de ventana, metros de tubería, artefactos…) nivel por nivel, y los supuestos (lo que el plano no trae y hubo que suponer para dibujar: dilos siempre). geometria=true escribe además el modelo completo, pieza por pieza, en un JSON en `carpeta` y devuelve la ruta.")
def modelo_3d(proyecto_id: str, geometria: bool = False, carpeta: str | None = None) -> dict[str, Any]:
    r = S.modelo_3d(proyecto_id, geometria=False)
    if geometria:
        import json

        texto = json.dumps(S.modelo_3d(proyecto_id), ensure_ascii=False)
        r["ruta_geometria"] = str(S.guardar(texto, _carpeta(carpeta), f"{proyecto_id}-modelo3d.json"))
    return r


@mcp.tool(description="Cubica el proyecto desde sus planos y lo contrasta con su presupuesto. Devuelve: «parametros» (cada parámetro de cubicación que el plano permite medir, con el valor del presupuesto, el del plano, cómo se midió y su estado: coincide, revisar o difiere); «partidas» (las que cambian si se recalcula el criterio del propio presupuesto con las medidas del plano, con su diferencia en UF); «materiales» (cantidad según el modelo 3D y, donde hay una partida con la misma unidad, su valor en UF); y «resumen» con una frase lista para citar. El agente propone; quien decide es la persona.")
def cubicar_materiales(proyecto_id: str) -> dict[str, Any]:
    return S.cubicacion(proyecto_id)


@mcp.tool(description="Escribe la página 3D del proyecto (un HTML que abre directo en el navegador, sin red): el edificio con un color por material, capas que se prenden y apagan, corte piso a piso, pisos separados, Vista 2D / Vista 3D y, al lado, la comparación con el presupuesto. Devuelve la ruta.")
def dibujar_3d(proyecto_id: str, carpeta: str | None = None) -> dict[str, Any]:
    html = S.visor_3d(proyecto_id)
    ruta = S.guardar(html, _carpeta(carpeta), f"{proyecto_id}-3d.html")
    return {"ruta": str(ruta), "bytes": len(html.encode("utf-8"))}


@mcp.tool(description="Exporta el proyecto a un DXF para AutoCAD (R2010, metros) con las dos vistas en el mismo dibujo: la planta en sus capas de origen (A-*, E-*, S-*, EL-*) y el edificio en 3D, una capa por material (NB3D-HORMIGON-MUROS, NB3D-TABIQUE, NB3D-VENTANA, NB3D-AGUA-FRIA…), cada una con su color y, en la descripción, la cantidad cubicada. vista: «3d» (por omisión) o «2d», la vista con que abre. El dibujo trae además la hoja de detalles de Cady (capas NBDET-*) y las mejores mejoras de material (capas NBOPT-*). Dentro de AutoCAD (nextbrick.lsp): NB2DMODE y NB3DMODE cambian de vista, NBAESTHETIC pone la versión visual y NBOPTIMAL muestra las mejoras óptimas. Devuelve la ruta.")
def exportar_dxf_3d(proyecto_id: str, vista: str = "3d", carpeta: str | None = None) -> dict[str, Any]:
    dxf = S.dxf_3d(proyecto_id, vista=vista)
    ruta = S.guardar(dxf, _carpeta(carpeta), f"{proyecto_id}-3d.dxf")
    return {"ruta": str(ruta), "bytes": len(dxf), "vista": vista, "comandos_autocad": ["NB2DMODE", "NB3DMODE", "NBAESTHETIC", "NBOPTIMAL", "NBHOJA", "NBREDES", "NBRAYOSX"]}


@mcp.tool(description="Cady: los detalles constructivos de un proyecto y sus alternativas. Para cada detalle (muro perimetral y canto de losa, mezcla del hormigón, ventanas, cubierta) devuelve lo que el proyecto trae hoy («actual», con su partida del presupuesto) y las alternativas más económicas o más ecológicas, cada una con: qué cambia, la transmitancia U calculada capa por capa (NCh853), cuánto mejora, qué gana, qué cuesta, qué arrastra (especialidades, partidas, obra) y sus fuentes. «optimas» dice cuál es la mejor de cada detalle según el enfoque (ecologica o economica). Regla: una alternativa sin fuente pública verificada no se muestra (va en «descartadas»). Cady propone; quien firma el proyecto decide. Los dos proyectos son FICTICIOS: dilo siempre.")
def detalles_del_proyecto(proyecto_id: str) -> dict[str, Any]:
    return S.detalles(proyecto_id)


@mcp.tool(description="Escribe la página de Cady con los detalles del proyecto (un HTML que abre directo en el navegador): cada detalle con su corte dibujado, sus alternativas, la óptima más ecológica o más económica y las fuentes. Devuelve la ruta.")
def dibujar_detalles(proyecto_id: str, carpeta: str | None = None) -> dict[str, Any]:
    html = S.pagina_detalles(proyecto_id)
    ruta = S.guardar(html, _carpeta(carpeta), f"{proyecto_id}-detalles.html")
    return {"ruta": str(ruta), "bytes": len(html.encode("utf-8"))}


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
