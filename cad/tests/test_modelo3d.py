"""3D y materiales: del juego de planos DXF al edificio levantado, su cubicación y la comparación con el presupuesto.

Los dos proyectos son los del paquete «Documentación tipo» de la Hack 2026 CChC (ficticios). Las cifras esperadas
están en la hoja «Parámetros» de cada presupuesto: aquí se comprueba que el motor las vuelve a medir en los planos.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import ezdxf
import pytest

from nextbrick_cad import modelo3d as M
from nextbrick_cad import servicios as S
from nextbrick_cad.dxf3d import BLOQUE, CAPAS_2D, documento
from nextbrick_cad.planos import medidas
from nextbrick_cad.proyectos import cargar_proyecto, listar_proyectos
from nextbrick_cad.visor3d import generar_visor

BOLDOS, AROMOS = "parque-los-boldos", "mirador-los-aromos"
LSP = Path(__file__).resolve().parents[1] / "autocad" / "nextbrick.lsp"


@pytest.fixture(scope="module", params=[BOLDOS, AROMOS])
def proyecto(request):
    return cargar_proyecto(request.param)


@pytest.fixture(scope="module")
def boldos():
    return cargar_proyecto(BOLDOS)


@pytest.fixture(scope="module")
def aromos():
    return cargar_proyecto(AROMOS)


def test_estan_los_dos_proyectos_y_dicen_que_son_ficticios():
    assert listar_proyectos() == [AROMOS, BOLDOS]
    for i in (AROMOS, BOLDOS):
        f = cargar_proyecto(i).ficha()
        assert f["ficticio"] is True and "Hack 2026 CChC" in f["fuente"]


def test_proyecto_desconocido_dice_cuales_hay():
    with pytest.raises(KeyError, match="parque-los-boldos"):
        cargar_proyecto("no-existe")


# --------------------------------------------------------------------------- lectura de planos

# lo que el plano mide igual que el presupuesto, parámetro por parámetro
EXACTOS = ["L", "W", "a_planta", "pisos", "subt", "h_piso", "e_losa", "e_ext", "e_int", "fach", "a_hum", "a_seca",
           "per_bano", "banos_piso", "dorm_piso", "u_piso"]


def test_los_planos_vuelven_a_medir_los_parametros_del_presupuesto(proyecto):
    med = medidas(proyecto.planos)
    for cod in EXACTOS:
        assert med[cod]["valor"] == pytest.approx(proyecto.parametros[cod]["valor"], abs=0.011), cod
        assert med[cod]["como"]


def test_subterraneo_de_los_aromos(aromos):
    med = medidas(aromos.planos)
    assert (med["h_subt"]["valor"], med["a_subt"]["valor"], med["p_subt"]["valor"]) == (2.8, 1360.0, 148.0)
    assert len(aromos.planos.subterraneo.estacionamientos) == 47  # 34 estacionamientos y 13 bodegas por nivel
    assert aromos.planos.subterraneo.proyeccion_torre[:2] == (0.0, 11.0)


def test_pasillo_exterior_de_los_boldos(boldos):
    assert medidas(boldos.planos)["a_pasillo"]["valor"] == 45.0
    assert "a_pasillo" not in medidas(cargar_proyecto(AROMOS).planos)  # el de Los Aromos es interior: no se mide así


def test_lo_que_el_plano_no_confirma(boldos, aromos):
    """Muros interiores y tabiques: el plano dibuja menos de lo que usa el presupuesto."""
    b, a = medidas(boldos.planos), medidas(aromos.planos)
    assert (b["m_int"]["valor"], boldos.parametros["m_int"]["valor"]) == (36.0, 62)
    assert (a["m_int"]["valor"], aromos.parametros["m_int"]["valor"]) == (124.0, 140)
    assert b["tab"]["valor"] == pytest.approx(119.05, abs=0.01) and a["tab"]["valor"] == pytest.approx(201.47, abs=0.01)


def test_un_muro_dibujado_sobre_otro_cuenta_una_vez(boldos):
    p = boldos.planos
    assert len(p.muros) == 8  # el DXF trae 10 rectángulos: los dos del núcleo (e=25) van encima de dos divisorios
    assert sorted(round(m.largo, 2) for m in p.muros if m.perimetral) == [9.0, 9.0, 30.0, 30.0]
    assert p.espesores_muro == {"M-1": 0.15, "M-2": 0.15, "M-4": 0.25} and p.espesor_losa == 0.14


def test_niveles_del_corte(boldos, aromos):
    assert [(n.nombre, n.npt) for n in boldos.planos.niveles] == [
        ("Piso 1", 0.0), ("Piso 2", 2.5), ("Piso 3", 5.0), ("Cubierta", 7.5)]
    n = aromos.planos.niveles
    assert (n[0].npt, n[0].tipo, n[-1].npt, n[-1].tipo) == (-5.6, "subterraneo", 35.7, "cubierta")


def test_vanos_e_instalaciones(boldos):
    p = boldos.planos
    assert (len(p.ventanas), len(p.puertas), len(p.barandas)) == (14, 4, 1)
    assert {a.tipo for a in p.artefactos} == {"WC", "LAV", "DUCHA", "LP", "CALEF", "LAVAD"}
    assert (len(p.shafts), len(p.luminarias), len(p.enchufes)) == (4, 60, 52)
    assert [t.rotulo for t in p.tableros] == ["TD-01", "TD-02", "TD-03", "TD-04"]
    assert {t.red for t in p.tuberias} == {"agua_fria", "agua_caliente", "alcantarillado", "canalizacion"}


# --------------------------------------------------------------------------- modelo 3D

def test_modelo_los_boldos(boldos):
    m = M.construir(boldos)
    assert [n["id"] for n in m["niveles"]] == ["P1", "P2", "P3"]
    assert m["niveles"][0]["losa"]["material"] == "radier" and m["niveles"][1]["losa"]["material"] == "hormigon_losas"
    assert m["caja"] == {"x0": 0.0, "y0": 0.0, "x1": 30.0, "y1": 10.5, "z0": 0.0, "z1": 7.64}
    assert set(m["plantas"]) == {"tipo"} and json.dumps(m)  # todo es JSON
    for pz in m["plantas"]["tipo"]:
        assert pz["material"] in M.MATERIAL and pz["forma"] in ("prisma", "tubo", "cilindro")


def test_modelo_los_aromos_tiene_torre_sobre_subterraneo(aromos):
    m = M.construir(aromos)
    assert [n["id"] for n in m["niveles"]] == ["S2", "S1"] + [f"P{i}" for i in range(1, 15)]
    p1 = next(n for n in m["niveles"] if n["id"] == "P1")
    assert (p1["dx"], p1["dy"]) == (0.0, 11.0)             # la torre va donde el subterráneo marca su proyección
    assert p1["losa"]["rotulo"] == "Losa sobre el subterráneo" and p1["losa"]["cant"] == pytest.approx(1360 * 0.15)
    assert m["caja"]["z0"] == -5.6 and m["caja"]["y1"] == 40.0


def test_el_muro_se_parte_en_sus_ventanas(boldos):
    piezas = M.construir(boldos)["plantas"]["tipo"]
    vidrios = [p for p in piezas if p["material"] == "vidrio"]
    assert len(vidrios) == 14
    assert all(p["z0"] == pytest.approx(0.14 + M.ANTEPECHO) and p["z1"] == pytest.approx(0.14 + M.DINTEL) for p in vidrios)
    # antepecho y dintel de cada ventana, en hormigón
    assert sum(1 for p in piezas if p["tipo"] == "muro_perimetral" and p["z1"] == pytest.approx(0.14 + M.ANTEPECHO)) == 14
    assert sum(1 for p in piezas if p["tipo"] == "muro_perimetral" and p["z0"] == pytest.approx(0.14 + M.DINTEL)) >= 14


def test_supuestos_declarados(proyecto):
    que = [s["que"] for s in M.construir(proyecto)["supuestos"]]
    assert "Alto de las ventanas" in que and "Espesor de los tabiques" in que and "Verticales de los shafts" in que


def test_lo_esquematico_se_dibuja_pero_no_se_cubica(boldos):
    m = M.construir(boldos)
    assert any(p.get("esquematico") for p in m["sueltas"]) and any(p.get("esquematico") for p in m["plantas"]["tipo"])
    assert "escalera" not in {f["material"] for f in M.cubicar(m)}


def test_cubicacion_por_material_los_boldos(boldos):
    filas = {f["material"]: f for f in M.cubicar(M.construir(boldos))}
    assert filas["hormigon_losas"]["cantidad"] == pytest.approx(315 * 0.14 * 3)      # tres losas, cubierta incluida
    assert filas["radier"]["cantidad"] == 315.0
    assert filas["piso_humedo"]["cantidad"] == pytest.approx(68.96 * 3, abs=0.02)
    assert filas["piso_seco"]["cantidad"] == pytest.approx(165.04 * 3, abs=0.02)
    assert filas["tabique"]["cantidad"] == pytest.approx(119.05 * 2.36 * 3, abs=0.05)  # largo × altura libre × pisos
    assert filas["puerta"]["cantidad"] == 12 and filas["artefacto"]["cantidad"] == 108
    assert filas["hormigon_losas"]["por_nivel"] == {"P2": 44.1, "P3": 44.1, "cubierta": 44.1}
    assert filas["hormigon_muros"]["unidad_txt"] == "m³" and filas["hormigon_muros"]["capa"] == "NB3D-HORMIGON-MUROS"


def test_piezas_absolutas_llevan_cada_nivel_a_su_cota(aromos):
    m = M.construir(aromos)
    zs = {nivel: pz["z0"] for pz, nivel in M.piezas_absolutas(m) if pz["tipo"] == "losa" and nivel}
    assert zs["S2"] == -5.6 and zs["P1"] == 0.0 and zs["P14"] == pytest.approx(33.15)


# --------------------------------------------------------------------------- contra el presupuesto

def test_criterio_del_presupuesto():
    v = {"fach": 78, "e_ext": 0.15, "h_piso": 2.5, "pisos": 3, "f_vanos": 0.85}
    assert M.evaluar_criterio("fach*e_ext*h_piso*pisos*f_vanos", v) == pytest.approx(74.5875)
    assert M.evaluar_criterio("(pisos+1)*2.1 - 1", v) == pytest.approx(7.4)
    for malo in ("__import__('os')", "fach**2", "otra*2", "fach if 1 else 2", "open('x')", "fach;1"):
        with pytest.raises(ValueError):
            M.evaluar_criterio(malo, v)


def test_comparar_los_boldos(boldos):
    c = M.comparar(boldos)
    r = c["resumen"]
    assert (r["parametros_medidos"], r["parametros_coinciden"], r["parametros_por_revisar"]) == (19, 17, ["m_int", "tab"])
    estados = {f["codigo"]: f["estado"] for f in c["parametros"]}
    assert estados["m_int"] == "difiere" and estados["tab"] == "revisar" and estados["fach"] == "coincide"
    assert r["partidas_recalculadas"] == 9 and r["diferencia_costo_directo_uf"] == pytest.approx(-502.1, abs=0.1)
    assert "17 de los 19" in r["frase"] and "muros HA interiores" in r["frase"] and "baja 502,1 UF" in r["frase"]
    h30 = next(f for f in c["partidas"] if f["item"] == "3.8")
    assert (h30["cantidad_presupuesto"], h30["cantidad_plano"], h30["cambia_por"]) == (59.29, 34.42, ["m_int"])
    assert c["ficticio"] is True


def test_la_partida_recalculada_reproduce_primero_la_del_presupuesto(proyecto):
    por_item = {p["item"]: p for p in proyecto.partidas}
    for f in M.comparar(proyecto)["partidas"]:
        assert f["cantidad_presupuesto"] == pytest.approx(por_item[f["item"]]["cantidad"], rel=0.005)


def test_materiales_valorizados(boldos):
    mats = {f["material"]: f for f in M.comparar(boldos)["materiales"]}
    losas = mats["hormigon_losas"]
    assert losas["partidas"] == ["3.9"] and losas["diferencia_pct"] == 0.0 and losas["valor_modelo_uf"] == losas["total_presupuesto_uf"]
    assert mats["agua_fria"]["pu_uf"] is None  # el presupuesto la paga por departamento, no por metro: no se valoriza
    assert mats["vidrio"]["diferencia_pct"] < -30  # el plano dibuja ventanas en una sola fachada


# --------------------------------------------------------------------------- DXF con las dos vistas

@pytest.fixture(scope="module")
def dxf_boldos(boldos):
    return documento(boldos)


def test_dxf_3d_una_capa_por_material_y_la_planta_en_las_suyas(dxf_boldos):
    capas = {c.dxf.name: c for c in dxf_boldos.layers}
    nb3d = [n for n in capas if n.startswith("NB3D-")]
    assert len(nb3d) == 20 and "NB3D-HORMIGON-MUROS" in nb3d and "A-MURO-HA" in capas and "S-ALC" in capas
    assert capas["NB3D-HORMIGON-MUROS"].description.startswith("Hormigón armado H30 · muros · 121.44")
    assert tuple(capas["NB3D-VENTANA"].rgb) == (0x7C, 0xC4, 0xE8)
    # abre en 3D: la planta apagada, el edificio prendido
    assert all(not capas[n].is_off() for n in nb3d)
    assert all(capas[n].is_off() for n in capas if n.startswith(("A-", "E-", "S-", "EL-")))
    assert dxf_boldos.audit().errors == []


def test_dxf_3d_un_bloque_por_planta_insertado_en_cada_nivel(dxf_boldos, aromos):
    ins = [e for e in dxf_boldos.modelspace() if e.dxftype() == "INSERT"]
    assert sorted(e.dxf.insert.z for e in ins) == [0.0, 2.5, 5.0] and {e.dxf.name for e in ins} == {BLOQUE + "TIPO"}
    bloque = dxf_boldos.blocks[BLOQUE + "TIPO"]
    assert {e.dxf.layer for e in bloque} >= {"NB3D-HORMIGON-MUROS", "NB3D-TABIQUE", "NB3D-VENTANA", "NB3D-AGUA-FRIA"}
    assert all(e.dxftype() == "POLYLINE" and e.is_poly_face_mesh for e in bloque)
    doc = documento(aromos, vista="2d")
    ins = [e for e in doc.modelspace() if e.dxftype() == "INSERT"]
    assert len(ins) == 16 and {(e.dxf.insert.x, e.dxf.insert.y) for e in ins if e.dxf.name.endswith("TIPO")} == {(0.0, 11.0)}
    assert all(c.is_off() for c in doc.layers if c.dxf.name.startswith("NB3D-"))
    assert not doc.layers.get("A-MURO-HA").is_off()


def test_dxf_3d_vista_invalida(boldos):
    with pytest.raises(ValueError, match="2d"):
        documento(boldos, vista="isometrica")


def test_nextbrick_lsp_tiene_los_dos_modos_con_las_mismas_capas():
    lsp = LSP.read_text(encoding="utf-8")
    assert "(defun c:NB2DMODE ()" in lsp and "(defun c:NB3DMODE ()" in lsp
    patron = re.search(r'\(setq nb:\*capas-planta\* "([^"]+)"\)', lsp).group(1)
    assert tuple(patron.split(",")) == CAPAS_2D
    assert "NB3DMODE" in lsp.split("(defun c:NBAYUDA ()")[1]  # la ayuda los nombra


# --------------------------------------------------------------------------- visor y puertas

def test_visor_html(boldos):
    html = generar_visor(boldos, three_url="/vendor/three.module.min.js")
    datos = json.loads(re.search(r'<script type="application/json" id="datos">(.*?)</script>', html, re.S).group(1).replace("<\\/", "</"))
    assert datos["modelo"]["proyecto"]["id"] == BOLDOS and datos["comparacion"]["resumen"]["parametros_coinciden"] == 17
    assert 'import("/vendor/three.module.min.js")' in html and "Proyecto ficticio" in html
    assert 'data-modo="2d"' in html and 'data-modo="3d"' in html
    solo = generar_visor(boldos)   # sin URL: three va dentro de la página (o, sin web/vendor, se pide a un CDN)
    assert 'id="three-module"' in solo or "cdn.jsdelivr.net" in solo


def test_servicios(boldos):
    assert [p["id"] for p in S.proyectos()["proyectos"]] == [AROMOS, BOLDOS]
    r = S.modelo_3d(BOLDOS, geometria=False)
    assert "plantas" not in r and r["piezas_por_planta"]["tipo"] > 300 and r["materiales"][0]["material"] == "hormigon_muros"
    assert S.cubicacion(BOLDOS)["resumen"]["parametros_medidos"] == 19
    assert S.dxf_3d(BOLDOS, vista="2d").startswith("  0\nSECTION")


def test_api():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from nextbrick_cad.api import router

    app = FastAPI()
    app.include_router(router, prefix="/api/cad")
    c = TestClient(app)
    assert [p["id"] for p in c.get("/api/cad/proyectos").json()["proyectos"]] == [AROMOS, BOLDOS]
    assert "plantas" in c.get(f"/api/cad/proyectos/{BOLDOS}/modelo3d").json()
    assert "plantas" not in c.get(f"/api/cad/proyectos/{BOLDOS}/modelo3d?geometria=false").json()
    assert c.get(f"/api/cad/proyectos/{AROMOS}/cubicacion").json()["resumen"]["parametros_coinciden"] == 19
    r = c.get(f"/api/cad/proyectos/{BOLDOS}/3d?three=/vendor/three.module.min.js")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    r = c.get(f"/api/cad/proyectos/{BOLDOS}/dxf3d?vista=2d")
    assert r.status_code == 200 and f"{BOLDOS}-3d.dxf" in r.headers["content-disposition"]
    assert c.get("/api/cad/proyectos/no-existe/cubicacion").status_code == 404
    assert c.get(f"/api/cad/proyectos/{BOLDOS}/dxf3d?vista=x").status_code == 422
    assert c.get(f"/api/cad/proyectos/{BOLDOS}/3d?three=https://otro.sitio/x.js").status_code == 422


def test_herramientas_mcp(tmp_path):
    from nextbrick_cad import servidor as sv

    assert len(sv.listar_proyectos()["proyectos"]) == 2
    r = sv.modelo_3d(BOLDOS, geometria=True, carpeta=str(tmp_path))
    assert "plantas" in json.loads(Path(r["ruta_geometria"]).read_text(encoding="utf-8"))
    assert sv.cubicar_materiales(BOLDOS)["resumen"]["frase"]
    assert Path(sv.dibujar_3d(BOLDOS, carpeta=str(tmp_path))["ruta"]).read_text(encoding="utf-8").startswith("<!DOCTYPE html>")
    r = sv.exportar_dxf_3d(BOLDOS, carpeta=str(tmp_path))
    assert {"NB2DMODE", "NB3DMODE", "NBAESTHETIC", "NBOPTIMAL"} <= set(r["comandos_autocad"]) and ezdxf.readfile(r["ruta"]).layers.has_entry("NB3D-TABIQUE")


# --------------------------------------------------------------------------- terreno y entorno (OpenStreetMap)

@pytest.mark.parametrize("pid, ancho, fondo", [(BOLDOS, 36.0, 26.0), (AROMOS, 40.0, 42.0)])
def test_terreno_sale_de_la_superficie_y_el_perimetro_del_presupuesto(pid, ancho, fondo):
    pr = cargar_proyecto(pid)
    t = M.terreno_de(pr)
    assert (t["ancho"], t["fondo"]) == (ancho, fondo) and t["cabe"]
    assert t["ancho"] * t["fondo"] == pr.parametros["a_terreno"]["valor"]
    assert 2 * (t["ancho"] + t["fondo"]) == pr.parametros["p_terreno"]["valor"]
    # el edificio queda centrado en el terreno
    c = M.construir(pr)["caja"]
    assert t["x0"] + t["ancho"] / 2 == pytest.approx((c["x0"] + c["x1"]) / 2, abs=0.02)
    assert t["y0"] + t["fondo"] / 2 == pytest.approx((c["y0"] + c["y1"]) / 2, abs=0.02)


@pytest.mark.parametrize("pid", [BOLDOS, AROMOS])
def test_entorno_de_openstreetmap_declarado_como_ilustrativo(pid):
    pr = cargar_proyecto(pid)
    e = M.construir(pr)["entorno"]
    assert e["calles"] and e["edificios"] and e["ilustrativa"] is True
    assert "OpenStreetMap" in e["licencia"] and "ficticio" in e["nota"] and "supuesto" in e["nota"]
    assert e["calle_frente"] and any(c["nombre"] == e["calle_frente"] for c in e["calles"])
    # ningún vecino dibujado encima del terreno, y la calle del frente pasa por delante (y menor que el terreno)
    from shapely.geometry import LineString, Polygon

    terreno = Polygon(e["terreno"]["puntos"])
    assert all(Polygon(b["puntos"]).intersection(terreno).area <= 1.0 for b in e["edificios"] if len(b["puntos"]) >= 3)
    frente = [LineString(c["puntos"]) for c in e["calles"] if c["nombre"] == e["calle_frente"]]
    assert min(f.distance(terreno) for f in frente) < 8.0
    ctx = json.loads((pr.carpeta / "contexto.json").read_text(encoding="utf-8"))
    assert ctx["ubicacion_ilustrativa"] is True and ctx["origen"]["lat"] < -33


def test_sin_contexto_descargado_queda_solo_el_terreno(tmp_path):
    import shutil

    from nextbrick_cad.proyectos import Proyecto

    origen = cargar_proyecto(BOLDOS)
    shutil.copytree(origen.carpeta, tmp_path / "p", ignore=shutil.ignore_patterns("contexto.json"))
    e = M.entorno_de(Proyecto(BOLDOS, tmp_path / "p", origen.datos))
    assert e["terreno"]["ancho"] == 36.0 and e["calles"] == [] and e["licencia"] is None


@pytest.mark.parametrize("pid", [BOLDOS, AROMOS])
def test_dxf_trae_el_barrio_en_capas_propias_y_el_encuadre_del_edificio(pid):
    pr = cargar_proyecto(pid)
    doc = documento(pr)
    assert not doc.audit().errors
    capas = {c.dxf.name for c in doc.layers}
    assert {"NBCTX-TERRENO", "NBCTX-CALLE", "NBCTX-EDIFICIO", "NBCTX-TEXTO"} <= capas
    msp = doc.modelspace()
    assert sum(1 for x in msp if x.dxf.layer == "NBCTX-CALLE") == 1            # las calles, una sola lámina
    assert any(x.dxftype() == "TEXT" and "OpenStreetMap" in x.dxf.text and "ficticio" in x.dxf.text for x in msp)
    assert not [x for x in msp if x.dxf.layer == "0" and x.dxftype() != "INSERT"]   # las cotas, con la planta
    assert not doc.layers.get("NBCTX-CALLE").is_off() and doc.layers.get("A-COTAS").is_off()
    # el encuadre que lee nextbrick.lsp: el centro de la caja del edificio y un alto de vista mayor que el edificio
    c = M.construir(pr)["caja"]
    h = doc.header
    assert h["$USERI1"] == 3 and h["$USERR1"] == pytest.approx((c["x0"] + c["x1"]) / 2)
    assert h["$USERR4"] > c["z1"] - c["z0"] and h["$USERR5"] > c["y1"] - c["y0"]
    # las aristas de la triangulación quedan ocultas: en la lámina de calles hay índices negativos
    calle = next(x for x in msp if x.dxf.layer == "NBCTX-CALLE")
    assert any(v.dxf.get(f"vtx{k}", 0) < 0 for v in calle.vertices if v.is_face_record for k in range(3))


def test_visor_trae_el_interruptor_del_barrio():
    html = generar_visor(cargar_proyecto(AROMOS))
    assert 'id="cEntorno"' in html and "Dublé Almeyda" in html and "notaEntorno" in html
