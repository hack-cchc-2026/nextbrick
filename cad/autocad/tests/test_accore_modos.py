"""NB2DMODE y NB3DMODE en AutoCAD de verdad (AcCoreConsole), sobre el DXF 3D de un proyecto.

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


def _estado(ruta: Path) -> dict:
    doc = ezdxf.readfile(ruta)
    vp = doc.viewports.get("*Active")[0]
    return {
        "nb3d": sum(1 for c in doc.layers if c.dxf.name.startswith("NB3D-") and not c.is_off()),
        "planta": sum(1 for c in doc.layers if c.dxf.name.startswith(("A-", "E-", "S-", "EL-")) and not c.is_off()),
        "direccion": tuple(round(v, 2) for v in vp.dxf.direction),
        "insertos": sum(1 for e in doc.modelspace() if e.dxftype() == "INSERT"),
    }


@pytest.fixture(scope="module")
def sesion(tmp_path_factory):
    carpeta = tmp_path_factory.mktemp("modos")
    dxf = exportar_dxf_3d(cargar_proyecto("parque-los-boldos"), carpeta / "boldos-3d.dxf")
    (carpeta / "ipc").mkdir()
    pasos = {k: carpeta / f"{k}.dxf" for k in ("al_abrir", "tras_2d", "tras_3d")}
    lineas = [f'(setvar "TRUSTEDPATHS" {accore.lisp_ruta(LSP.parent)})',
              f'(setq nb:*carpeta* {accore.lisp_ruta(carpeta / "ipc")})',
              "(setq nb:*sin-sombra* T)",
              f"(load {accore.lisp_ruta(LSP)})",
              accore.dxfout(pasos["al_abrir"]), "NB2DMODE", accore.dxfout(pasos["tras_2d"]),
              "NB3DMODE", accore.dxfout(pasos["tras_3d"])]
    salida = accore.correr(lineas, carpeta, timeout=300, dibujo=dxf)
    return {"salida": salida, **{k: _estado(v) for k, v in pasos.items()}}


def test_autocad_abre_el_dxf_en_3d(sesion):
    e = sesion["al_abrir"]
    assert e["nb3d"] == 20 and e["planta"] == 0 and e["insertos"] == 3
    assert e["direccion"][2] > 0 and e["direccion"][0] < 0  # mirando desde arriba y de lado


def test_nb2dmode_deja_la_planta(sesion):
    e = sesion["tras_2d"]
    assert e["nb3d"] == 0 and e["planta"] > 10 and e["direccion"] == (0.0, 0.0, 1.0)
    assert "NextBrick: vista 2D: la planta con sus capas." in sesion["salida"]


def test_nb3dmode_vuelve_al_edificio(sesion):
    e = sesion["tras_3d"]
    assert e["nb3d"] == 20 and e["planta"] == 0 and e["direccion"] == (-1.0, -1.0, 1.0)
    assert "NextBrick: vista 3D: una capa por material" in sesion["salida"]
