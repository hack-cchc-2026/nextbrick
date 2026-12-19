"""NB2DMODE, NB3DMODE, NBAESTHETIC, NBOPTIMAL y NBREDES en AutoCAD de verdad (AcCoreConsole), sobre el DXF de un proyecto.

Se abre el DXF que exporta el motor (la planta en sus capas y el edificio en capas NB3D-*), se carga nextbrick.lsp y
se escriben los dos comandos. Después de cada uno se guarda el dibujo y se mira qué capas quedaron prendidas y hacia
dónde mira la vista.

AcCoreConsole no tiene gráficos y se cae con VSCURRENT (el estilo visual sombreado), así que aquí va
`nb:*sin-sombra*` en T: se prueba todo menos el sombreado, que solo existe en la ventana de AutoCAD.
"""

from __future__ import annotations

from pathlib import Path

import ezdxf
import pytest

import accore
from nextbrick_cad.dxf3d import exportar_dxf_3d
from nextbrick_cad.proyectos import cargar_proyecto

pytestmark = pytest.mark.skipif(not accore.disponible(), reason="AutoCAD 2027 para Mac no está instalado")

LSP = Path(__file__).resolve().parents[1] / "nextbrick.lsp"


def _on(doc, prefijo: str | tuple[str, ...]) -> list[str]:
    return sorted(c.dxf.name for c in doc.layers if c.dxf.name.startswith(prefijo) and not c.is_off())


def _estado(ruta: Path) -> dict:
    doc = ezdxf.readfile(ruta)
    vp = doc.viewports.get("*Active")[0]
    return {
        "nb3d": len(_on(doc, "NB3D-")),
        "planta": len(_on(doc, "A-")),
        "redes": len(_on(doc, ("E-", "S-", "EL-"))),
        "hoja": len(_on(doc, "NBDET-")),
        "barrio": len(_on(doc, "NBCTX-")),
        "optimas": _on(doc, "NBOPT-"),
        "relleno": bool(_on(doc, "NB2D-RELLENO")),
        "direccion": tuple(round(v, 2) for v in vp.dxf.direction),
        "centro": tuple(round(v, 1) for v in vp.dxf.center),
        "insertos": sum(1 for e in doc.modelspace() if e.dxftype() == "INSERT"),
        "vistas": sorted(v.dxf.name for v in doc.views),
    }


PASOS = ("al_abrir", "tras_3d", "optima_eco_3d", "estetica_3d", "tras_2d", "optima_uf_2d", "redes", "apagada", "hoja")


@pytest.fixture(scope="module")
def sesion(tmp_path_factory):
    """El recorrido de la demo: el clic abre en 2D; NB3DMODE; NBOPTIMAL; NBAESTHETIC; y de vuelta a la planta."""
    carpeta = tmp_path_factory.mktemp("modos")
    dxf = exportar_dxf_3d(cargar_proyecto("parque-los-boldos"), carpeta / "boldos.dxf", vista="2d")
    (carpeta / "ipc").mkdir()
    pasos = {k: carpeta / f"{k}.dxf" for k in PASOS}
    lineas = [f'(setvar "TRUSTEDPATHS" {accore.lisp_ruta(LSP.parent)})',
              f'(setq nb:*carpeta* {accore.lisp_ruta(carpeta / "ipc")})',
              "(setq nb:*sin-sombra* T)",
              f"(load {accore.lisp_ruta(LSP)})",
              accore.dxfout(pasos["al_abrir"]),
              "NB3DMODE", accore.dxfout(pasos["tras_3d"]),
              "NBOPTIMAL", "", accore.dxfout(pasos["optima_eco_3d"]),          # Enter: la primera, ecológica
              "NBAESTHETIC", accore.dxfout(pasos["estetica_3d"]),
              "NB2DMODE", accore.dxfout(pasos["tras_2d"]),                       # sigue la ecológica y la versión visual
              "NBOPTIMAL", "", accore.dxfout(pasos["optima_uf_2d"]),            # Enter: la siguiente, económica
              "NBREDES", accore.dxfout(pasos["redes"]),
              "NBOPTIMAL", "A", "NBAESTHETHIC", accore.dxfout(pasos["apagada"]),  # apagar, y el alias con h
              "NBHOJA", accore.dxfout(pasos["hoja"])]
    salida = accore.correr(lineas, carpeta, timeout=400, dibujo=dxf)
    c = ezdxf.readfile(dxf).views.get("NB-2D").dxf.center
    return {"salida": salida, "vista_2d": (c[0], c[1]), **{k: _estado(v) for k, v in pasos.items()}}


def test_el_clic_abre_en_2d_con_la_hoja_de_detalles(sesion):
    e = sesion["al_abrir"]
    assert e["nb3d"] == 0 and e["planta"] >= 8 and e["hoja"] >= 6 and e["insertos"] == 3
    assert e["redes"] == 0 and e["barrio"] == 0 and e["optimas"] == [] and not e["relleno"]
    assert e["direccion"] == (0.0, 0.0, 1.0)
    assert {"NB-2D", "NB-PLANTA", "NB-DETALLES", "NB-D1"} <= set(e["vistas"])


def test_nb3dmode_pasa_al_edificio(sesion):
    e = sesion["tras_3d"]
    assert e["nb3d"] == 20 and e["planta"] == 0 and e["hoja"] == 0 and e["barrio"] > 0
    assert e["direccion"] == (-1.0, -1.0, 1.0)
    assert "NextBrick: vista 3D: una capa por material" in sesion["salida"]


def test_nboptimal_muestra_las_mejoras_ecologicas_sobre_el_edificio(sesion):
    assert sesion["optima_eco_3d"]["optimas"] == ["NBOPT-ECO-3D"]
    s = sesion["salida"]
    assert "las mejores mejoras, más ecológicas (verde), sobre el edificio." in s
    assert "MEJORAS ÓPTIMAS · MÁS ECOLÓGICA" in s and "D1 Muro perimetral y canto de losa: A" in s
    assert s.index("MEJORAS ÓPTIMAS · MÁS ECOLÓGICA") < s.index("D1 Muro perimetral y canto de losa: A")  # en orden


def test_nbaesthetic_en_3d_no_toca_las_capas(sesion):
    assert sesion["estetica_3d"]["nb3d"] == 20 and not sesion["estetica_3d"]["relleno"]
    assert "versión visual: cada material con su color" in sesion["salida"]


def test_nb2dmode_vuelve_a_la_planta_con_lo_elegido(sesion):
    e = sesion["tras_2d"]
    assert e["nb3d"] == 0 and e["barrio"] == 0 and e["planta"] >= 8 and e["hoja"] >= 6 and e["redes"] == 0
    assert e["direccion"] == (0.0, 0.0, 1.0)
    assert e["optimas"] == ["NBOPT-ECO-2D", "NBOPT-ECO-TXT"] and e["relleno"]  # la versión visual sigue puesta
    v = sesion["vista_2d"]                                                    # el encuadre guardado en el DXF (NB-2D)
    assert abs(e["centro"][0] - v[0]) < 0.2 and abs(e["centro"][1] - v[1]) < 0.2
    assert "NextBrick: vista 2D: la planta con sus capas." in sesion["salida"]


def test_nboptimal_otra_vez_pasa_a_las_economicas(sesion):
    assert sesion["optima_uf_2d"]["optimas"] == ["NBOPT-UF-2D", "NBOPT-UF-TXT"]
    assert "más económicas (azul), sobre la planta y marcadas en la hoja de detalles." in sesion["salida"]
    assert "MEJORAS ÓPTIMAS · MÁS ECONÓMICA" in sesion["salida"]


def test_nbredes_prende_las_instalaciones(sesion):
    assert sesion["redes"]["redes"] > 0 and sesion["optima_uf_2d"]["redes"] == 0


def test_apagar_deja_el_proyecto_como_llego(sesion):
    e = sesion["apagada"]
    assert e["optimas"] == [] and not e["relleno"]
    assert "mejoras apagadas: el proyecto como llegó." in sesion["salida"]


def test_nbhoja_encuadra_la_hoja(sesion):
    assert sesion["hoja"]["centro"] != sesion["apagada"]["centro"]
    assert "la hoja de detalles completa." in sesion["salida"]
