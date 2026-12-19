"""Las tres puertas: CLI, servidor MCP y API HTTP (FastAPI)."""

import asyncio
import json
import xml.etree.ElementTree as ET

import ezdxf
import pytest
from apoyo import FIXTURES

from nextbrick_cad.cli import main


def test_cli_verificar_escribe_tres_archivos(tmp_path, capsys):
    assert main(["--datos", str(FIXTURES), "verificar", "--vit", "vit-prueba", "--lote", "prueba-02", "--salida", str(tmp_path)]) == 0
    res = json.loads((tmp_path / "resultado.json").read_text(encoding="utf-8"))
    assert res["veredicto"] == "no_cabe"
    ET.fromstring((tmp_path / "plano.svg").read_text(encoding="utf-8"))
    assert ezdxf.readfile(tmp_path / "plano.dxf").layers.has_entry("NB-HUELLA")
    assert "no_cabe" in capsys.readouterr().out


def test_cli_verificar_ambos(tmp_path):
    assert main(["--datos", str(FIXTURES), "verificar", "--vit", "vit-prueba", "--lote", "angosto-629",
                 "--salida", str(tmp_path), "--regimen", "ambos"]) == 0
    assert {p.name for p in tmp_path.iterdir()} == {"resultado.json", "plano-general.svg", "plano-general.dxf",
                                                    "plano-iso-general.svg", "plano-art_6_2_9.svg",
                                                    "plano-art_6_2_9.dxf", "plano-iso-art_6_2_9.svg"}


def test_cli_comparar_y_errores(capsys):
    assert main(["--datos", str(FIXTURES), "comparar", "--vit", "vit-prueba", "--lotes", "prueba-01,prueba-02"]) == 0
    out = capsys.readouterr().out
    assert "prueba-01" in out and "verde" in out
    assert main(["--datos", str(FIXTURES), "verificar", "--vit", "nada", "--lote", "x", "--salida", "/tmp/no"]) == 2
    assert "No existe la VIT" in capsys.readouterr().err


def test_cli_verificar_dxf(tmp_path, capsys):
    main(["--datos", str(FIXTURES), "verificar", "--vit", "vit-prueba", "--lote", "prueba-01", "--salida", str(tmp_path)])
    assert main(["--datos", str(FIXTURES), "verificar-dxf", str(tmp_path / "plano.dxf")]) == 0
    assert "cabe" in capsys.readouterr().out


def test_servidor_mcp_tiene_las_herramientas(monkeypatch, tmp_path):
    monkeypatch.setenv("NEXTBRICK_CAD_DATA", str(FIXTURES))
    from nextbrick_cad import servidor

    nombres = {t.name for t in asyncio.run(servidor.mcp.list_tools())}
    assert nombres == {"listar_vit", "cargar_vit", "listar_lotes", "buscar_lote", "emplazar", "verificar", "complementar",
                       "comparar_lotes", "buscar_zonas", "exportar_dxf", "dibujar_svg", "verificar_dxf",
                       "sugerir_emplazamientos", "generar_demo", "correr_casos", "inicio_licitacion", "vista_demo",
                       "listar_proyectos", "modelo_3d", "cubicar_materiales", "dibujar_3d", "exportar_dxf_3d",
                       "detalles_del_proyecto", "dibujar_detalles"}
    r = servidor.verificar("vit-prueba", "prueba-01", regimen="ambos")
    assert r["veredictos"]["general"] == "cabe"
    ruta = servidor.dibujar_svg("vit-prueba", "prueba-01", carpeta=str(tmp_path))["ruta"]
    ET.parse(ruta)
    ruta = servidor.exportar_dxf("vit-prueba", "prueba-01", carpeta=str(tmp_path))["ruta"]
    assert servidor.verificar_dxf(ruta)["veredicto"] == "cabe"


def test_servidor_mcp_herramientas_nuevas(monkeypatch, tmp_path):
    monkeypatch.setenv("NEXTBRICK_CAD_DATA", str(FIXTURES))
    from nextbrick_cad import servidor

    iso = servidor.dibujar_svg("vit-prueba", "prueba-01", carpeta=str(tmp_path), vista="isometrica")
    assert iso["ruta"].endswith("-isometrica.svg") and ET.parse(iso["ruta"]).getroot().get("class").startswith("nb-svg")
    sug = servidor.sugerir_emplazamientos("vit-prueba", "prueba-01", n=3)
    assert 1 <= len(sug["sugerencias"]) <= 3
    casos = servidor.correr_casos()
    assert casos["total"] >= 3 and casos["difieren"] == 0 and casos["errores"] == 0
    assert servidor.correr_casos("fx-cabe-20x30")["total"] == 1
    with pytest.raises(ValueError):
        servidor.correr_casos("no-existe")
    demo = servidor.generar_demo(carpeta=str(tmp_path))
    assert demo["ruta"].endswith("index.html") and demo["dxf"] > 0


@pytest.fixture
def cliente(monkeypatch):
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from nextbrick_cad.api import router

    monkeypatch.setenv("NEXTBRICK_CAD_DATA", str(FIXTURES))
    app = FastAPI()
    app.include_router(router, prefix="/api/cad")
    return TestClient(app)


def test_api(cliente):
    assert {v["id"] for v in cliente.get("/api/cad/vit").json()} >= {"vit-prueba"}
    assert cliente.get("/api/cad/lotes").status_code == 200
    assert cliente.get("/api/cad/lotes/prueba-01").json()["zona"]["zona"] == "ZP1"
    assert cliente.get("/api/cad/lotes/nada").status_code == 404

    r = cliente.post("/api/cad/verificar", json={"vit": "vit-prueba", "lote": "prueba-01"})
    j = r.json()
    assert r.status_code == 200 and j["veredicto"] == "cabe"
    raiz = ET.fromstring(j["svg"])  # el SVG regenerado viaja en la misma respuesta
    assert raiz.get("viewBox") and raiz.get("width") is None

    movido = cliente.post("/api/cad/verificar", json={"vit": "vit-prueba", "lote": "prueba-01",
                                                      "emplazamiento": {"x": 1.0, "y": 3.0}}).json()
    assert movido["veredicto"] == "no_cabe" and movido["emplazamiento"]["modo"] == "manual"
    assert movido["svg"] != j["svg"]

    ambos = cliente.post("/api/cad/verificar", json={"vit": "vit-prueba", "lote": "angosto-629", "regimen": "ambos"}).json()
    assert ambos["comparacion"] and ambos["general"]["svg"] and ambos["art_6_2_9"]["svg"]
    assert cliente.post("/api/cad/verificar", json={"vit": "vit-prueba", "lote": "prueba-01", "regimen": "x"}).status_code == 422

    c = cliente.post("/api/cad/comparar", json={"vit": "vit-prueba", "lotes": ["prueba-01", "prueba-02"]}).json()
    assert [f["lote"] for f in c["filas"]] == ["prueba-01", "prueba-02"]
    z = cliente.get("/api/cad/zonas/buscar", params={"vit": "vit-prueba", "frente_m": 20, "fondo_m": 30, "ancho_calle_m": 10})
    assert z.status_code == 200 and z.json()["resultados"]

    d = cliente.get("/api/cad/dxf", params={"vit": "vit-prueba", "lote": "prueba-01"})
    assert d.status_code == 200 and "attachment" in d.headers["content-disposition"]
    assert d.content.startswith(b"  0\nSECTION")
