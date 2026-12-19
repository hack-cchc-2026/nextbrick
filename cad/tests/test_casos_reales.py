"""Casos reales calculados a mano (`cad/data/casos/casos-reales.json`) contra el motor.

Un test por caso: compara el veredicto, el estado de cada chequeo esperado y sus valores numéricos
dentro de la tolerancia. Si el archivo no existe todavía, se salta. Cuando el caso y el motor difieren
y creemos que el motor tiene razón, el caso queda como `xfail` con el motivo (ver `XFAIL`), sin tocar
el motor para que calce.
"""

import json

import pytest
from apoyo import FIXTURES, REALES

from nextbrick_cad.casos import RUTA_CASOS, cargar_casos, correr_caso, correr_casos, describir_diferencia, tabla_casos

ARCHIVO_REAL = REALES / RUTA_CASOS

# id del caso → por qué creemos que el motor tiene razón (se llena al revisar cada diferencia)
XFAIL: dict[str, str] = {}


def _casos_reales() -> list:
    if not ARCHIVO_REAL.exists():
        return [pytest.param(None, id="sin-archivo", marks=pytest.mark.skip(reason=f"no existe {ARCHIVO_REAL}"))]
    casos = json.loads(ARCHIVO_REAL.read_text(encoding="utf-8")).get("casos") or []
    if not casos:
        return [pytest.param(None, id="vacio", marks=pytest.mark.skip(reason="el archivo de casos está vacío"))]
    return [pytest.param(c, id=c["id"], marks=[pytest.mark.xfail(reason=XFAIL[c["id"]], strict=True)] if c["id"] in XFAIL else [])
            for c in casos]


def _mensaje(r: dict) -> str:
    lineas = [f"caso {r['id']} ({r['vit']} × {r['lote']}, {r['regimen']}): {r['resultado']}"]
    if r.get("error"):
        lineas.append(f"error: {r['error']}")
    lineas += ["  · " + describir_diferencia(d) for d in r["diferencias"]]
    lineas.append(f"cálculo del caso: {r.get('calculo')}")
    if r.get("por_que_importa"):
        lineas.append(f"por qué importa: {r['por_que_importa']}")
    return "\n".join(lineas)


@pytest.mark.parametrize("caso", _casos_reales())
def test_caso_real(reales, caso):
    r = correr_caso(reales, caso)
    assert r["comparados"] > 0 or r["resultado"] == "ERROR", f"el caso {caso['id']} no compara nada"
    assert r["resultado"] == "OK", _mensaje(r)


def test_casos_reales_no_usan_ids_inexistentes(reales):
    if not ARCHIVO_REAL.exists():
        pytest.skip("sin archivo de casos")
    for c in cargar_casos(reales):
        assert c["vit"] in reales.vits(), c["id"]
        assert c["lote"] in reales.lotes(), c["id"]


# ---------------------------------------------------------------- la comparación misma, con casos de prueba


def test_casos_de_prueba_pasan(datos):
    res = correr_casos(datos)
    assert res["total"] == 3 and res["ok"] == 3, tabla_casos(res)
    assert "3 OK" in tabla_casos(res)


def test_valor_fuera_de_tolerancia_difiere(datos):
    caso = cargar_casos(datos)[0] | {"chequeos_esperados": {"ocupacion_suelo": {"valor": 0.15, "tolerancia": 0.01}}}
    r = correr_caso(datos, caso)
    assert r["resultado"] == "DIFIERE"
    (d,) = r["diferencias"]
    assert d["chequeo"] == "ocupacion_suelo" and d["campo"] == "valor" and d["esperado"] == 0.15
    assert "se esperaba 0,15" in describir_diferencia(d)
    # dentro de la tolerancia: OK
    caso["chequeos_esperados"]["ocupacion_suelo"]["tolerancia"] = 0.02
    assert correr_caso(datos, caso)["resultado"] == "OK"


def test_veredicto_y_chequeo_inexistente(datos):
    caso = {"id": "x", "vit": "vit-prueba", "lote": "prueba-01", "veredicto_esperado": "no_cabe",
            "chequeos_esperados": {"no_existe": {"estado": "cumple"}}}
    r = correr_caso(datos, caso)
    campos = {d["campo"] for d in r["diferencias"]}
    assert campos == {"veredicto", "existe"}


def test_regimen_ambos_por_regimen(datos):
    caso = {"id": "x", "vit": "vit-prueba", "lote": "angosto-629", "regimen": "ambos",
            "veredicto_esperado": {"general": "no_cabe", "art_6_2_9": "cabe_sujeto_a_confirmacion"},
            "chequeos_esperados": {"general": {"distanciamientos": {"estado": "no_cumple"}},
                                   "art_6_2_9": {"patio_min": {"estado": "cumple"}}}}
    r = correr_caso(datos, caso)
    assert r["resultado"] == "OK", _mensaje(r)
    assert r["veredicto_obtenido"] == {"general": "no_cabe", "art_6_2_9": "cabe_sujeto_a_confirmacion"}


def test_caso_con_ids_desconocidos_es_error(datos):
    r = correr_caso(datos, {"id": "x", "vit": "no-existe", "lote": "prueba-01"})
    assert r["resultado"] == "ERROR" and r["error"]


def test_archivo_por_variable_de_entorno(datos, tmp_path, monkeypatch):
    from nextbrick_cad.casos import ENV_CASOS

    ruta = tmp_path / "c.json"
    ruta.write_text(json.dumps({"casos": [{"id": "a", "vit": "vit-prueba", "lote": "prueba-01", "veredicto_esperado": "cabe"}]}))
    monkeypatch.setenv(ENV_CASOS, str(ruta))
    assert correr_casos(datos)["total"] == 1
    monkeypatch.setenv(ENV_CASOS, str(tmp_path / "no.json"))
    with pytest.raises(FileNotFoundError):
        correr_casos(datos)


def test_cli_casos(capsys):
    from nextbrick_cad.cli import main

    assert main(["--datos", str(FIXTURES), "casos"]) == 0
    assert "OK" in capsys.readouterr().out
    assert main(["--datos", str(FIXTURES), "casos", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] == 3


def test_cli_casos_sale_con_1_si_difiere(tmp_path, capsys):
    from nextbrick_cad.cli import main

    ruta = tmp_path / "c.json"
    ruta.write_text(json.dumps({"casos": [{"id": "malo", "vit": "vit-prueba", "lote": "prueba-01", "veredicto_esperado": "no_cabe",
                                           "calculo": "a mano"}]}))
    assert main(["--datos", str(FIXTURES), "casos", "--archivo", str(ruta)]) == 1
    out = capsys.readouterr().out
    assert "DIFIERE" in out and "cálculo del caso: a mano" in out
