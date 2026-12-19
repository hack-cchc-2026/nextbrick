"""Cargador: lee la forma real de los archivos, con claves explícitas, y falla fuerte ante formas desconocidas."""

import copy
import json
import shutil

import pytest

from nextbrick_cad.datos import Datos, ErrorDatos, directorio_datos, handoff_desde_dict, normativa_desde_dicts, zona_desde_props
from nextbrick_cad.emplazar import distancia_oguc, distancia_rasante, rasante_oguc

from apoyo import FIXTURES, VIT_REAL


def _json(rel):
    return json.loads((FIXTURES / rel).read_text(encoding="utf-8"))


def test_directorio_por_variable_de_entorno(monkeypatch, tmp_path):
    monkeypatch.setenv("NEXTBRICK_CAD_DATA", str(tmp_path))
    assert directorio_datos() == tmp_path.resolve()
    monkeypatch.delenv("NEXTBRICK_CAD_DATA")
    assert directorio_datos().name == "data" and directorio_datos().parent.name == "cad"


def test_fixtures_cargan(datos):
    r = datos.resumen()
    assert r["avisos"] == []
    assert set(r["vit"]) == {"vit-prueba", "vit-baja", "baumax-ejemplo"}
    assert r["tramos_distanciamiento"] == 3 and r["rasante_regiones"] == 16 and r["regimen_6_2_9"]
    assert datos.vit("vit-prueba").con_vano == [True, True, True, False]
    assert datos.lote("alta-01").altitud_m == 2300


def test_zona_de_lote_prefiere_la_variante_que_lo_contiene(datos):
    # ZP1 está dos veces con valores distintos; el lote cae en la primera (cos 0,4), no en la otra (0,1)
    assert datos.zona_de_lote(datos.lote("prueba-01")).cos == 0.4
    assert datos.zona_en_punto(-71.695, -33.395).zona == "ZP1"
    assert datos.zona_en_punto(0, 0) is None


def test_ids_desconocidos_dan_keyerror_en_castellano(datos):
    with pytest.raises(KeyError, match="No existe la VIT"):
        datos.vit("nada")
    with pytest.raises(KeyError, match="No existe el lote"):
        datos.lote("nada")


# --------------------------------------------------------------------------- formas desconocidas → error


def _normativa(oguc):
    return normativa_desde_dicts(oguc, _json("normativa/zonas-termicas.json"), _json("normativa/zonas-sismicas.json"), [])


def test_oguc_con_clave_vieja_falla():
    o = _json("normativa/oguc.json")
    o["datos"]["rasantes"]["por_region"] = o["datos"]["rasantes"].pop("grados_por_region")
    with pytest.raises(ErrorDatos, match="grados_por_region"):
        _normativa(o)


def test_tramos_no_contiguos_fallan():
    o = _json("normativa/oguc.json")
    o["datos"]["distanciamientos"]["tramos"][1]["altura_desde_m"] = 4.0
    with pytest.raises(ErrorDatos):
        _normativa(o)


def test_condicion_629_con_verificable_desconocido_falla():
    o = _json("normativa/oguc.json")
    o["datos"]["densificacion_predial_6_2_9"]["condiciones"][0]["verificable"] = "quizas"
    with pytest.raises(ErrorDatos):
        _normativa(o)


def test_regla_de_zona_desconocida_falla():
    p = copy.deepcopy(_json("zonas/indice.json")[0])
    p["rasante"] = {"tipo": "misterio"}
    with pytest.raises(ErrorDatos):
        zona_desde_props(p, "prueba")


def test_regla_de_zona_nula_u_oguc_no_traen_valor_propio():
    p = copy.deepcopy(_json("zonas/indice.json")[0])
    p["rasante"], p["distanciamiento"] = None, {"tipo": "oguc"}
    z = zona_desde_props(p, "prueba")
    assert z.rasante is None
    assert z.distanciamiento.tipo == "oguc" and z.distanciamiento.metros is None
    p["distanciamiento"] = {"tipo": "valor", "metros": 3}
    assert zona_desde_props(p, "prueba").distanciamiento.metros == 3.0


def test_handoff_valida_unidades_y_pesos():
    h = _json("handoff/ejemplo-pasos-01-06.json")
    ok = handoff_desde_dict(copy.deepcopy(h))
    assert ok.uf_del_dia["valor_clp"] == 40000.0
    assert next(p for p in ok.precios if p.codigo_nb == "NB-TER-EPSI-080").historia_insuficiente
    malo = copy.deepcopy(h)
    # una compra de materiales trae precios sin unidad o en unidades que Cady no usa: se saltan, no es un error
    for rara in ("", "saco", "m²", None):
        otro = copy.deepcopy(h)
        otro["precios_uf"][0]["unidad"] = rara
        leido = handoff_desde_dict(otro)
        assert len(leido.precios) == len(ok.precios) - 1
        assert otro["precios_uf"][0]["codigo_nb"] not in [p.codigo_nb for p in leido.precios[:1]]
    malo = copy.deepcopy(h)
    malo["pesos_mandante"]["productividad"] = 10
    with pytest.raises(ErrorDatos, match="100"):
        handoff_desde_dict(malo)


def test_archivo_que_falta_es_aviso_no_error(tmp_path):
    shutil.copytree(FIXTURES, tmp_path / "data")
    (tmp_path / "data" / "handoff" / "ejemplo-pasos-01-06.json").unlink()
    d = Datos(tmp_path / "data")
    assert d.handoff() is None
    assert any("handoff" in a for a in d.avisos)


def test_json_invalido_falla(tmp_path):
    shutil.copytree(FIXTURES, tmp_path / "data")
    (tmp_path / "data" / "normativa" / "oguc.json").write_text("{no es json", encoding="utf-8")
    with pytest.raises(ErrorDatos):
        Datos(tmp_path / "data").normativa()


# --------------------------------------------------------------------------- datos reales (cad/data)


def test_real_tramos_de_distanciamiento(reales):
    t = reales.normativa().tramos_distanciamiento
    assert [(x.desde_m, x.hasta_m, x.con_vano_m, x.sin_vano_m) for x in t] == [
        (0.0, 3.5, 3.0, 1.4), (3.5, 7.0, 3.0, 2.5), (7.0, None, 4.0, 4.0)]


def test_real_rasantes_por_region(reales):
    g = reales.normativa().rasante_por_region
    assert all(g[r] == 80 for r in ("01", "02", "03", "15"))
    assert all(g[r] == 70 for r in ("04", "05", "06", "07", "08", "09", "13", "16"))
    assert all(g[r] == 60 for r in ("10", "11", "12", "14"))
    assert len(g) == 16


def test_real_densidad_bruta(reales):
    nv = reales.normativa()
    assert nv.habitantes_por_vivienda == 2.8
    assert nv.superficie_densidad == "bruta"
    assert nv.franja_bruta_max_m == 30.0


def test_real_vit(reales):
    v = reales.vit(VIT_REAL)
    xs, ys = [p[0] for p in v.huella], [p[1] for p in v.huella]
    assert v.altura_total_m == 8.21
    assert (round(max(xs) - min(xs), 2), round(max(ys) - min(ys), 2)) == (7.58, 9.17)


def test_real_distancias_de_la_vit(reales):
    """A 8,21 m: distanciamiento 4 m por cualquier fachada; rasante 1,45 / 2,99 / 4,74 m (80° / 70° / 60°)."""
    nv = reales.normativa()
    assert distancia_oguc(nv, 8.21, True) == distancia_oguc(nv, 8.21, False) == 4.0
    got = [round(distancia_rasante(8.21, rasante_oguc(nv, r)), 2) for r in ("01", "13", "10")]
    assert got == [1.45, 2.99, 4.74]


def test_real_bloque_629(reales):
    r = reales.normativa().regimen_6_2_9
    assert r is not None
    assert r.superficie_predio_min_m2 == 100 and r.antejardin_min_m == 2.0 and r.patio_min_m2 == 36
    assert (r.distanciamiento_con_vano_m, r.distanciamiento_sin_vano_m) == (2.5, 1.4)
    assert r.adosamiento.pct_max_deslinde == 60
    assert {c.id for c in r.condiciones} >= {"uso_residencial", "superficie_min", "unidades_por_superficie", "patio_min"}


def test_real_zona_termica_por_altitud(reales):
    t = reales.normativa().termicas
    lb = next(c for k, c in t.items() if "barnechea" in k)
    assert lb.zona is None and lb.por_altitud is not None


def test_real_lotes_y_zonas(reales):
    assert len(reales.lotes()) >= 5
    for lo in reales.lotes().values():
        assert reales.zona_de_lote(lo) is not None, lo.id


def test_real_catalogo_de_complementos(reales):
    fichas = reales.fichas()
    ids = {f["id"] for f in fichas}
    assert {"termico", "fundacion", "sanitario"} <= ids
    claves = {"zona_termica_lote", "suelo_tipo_lote", "alcantarillado_red_lote", "agua_potable_red_lote",
              "pct_ventanas_vit_supera_maximo_zona"}
    for f in fichas:
        for a in f["alternativas"]:
            assert set(a.get("aplica_si") or {}) <= claves, (f["id"], a["id"])
