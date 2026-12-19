"""La segunda licitación demo (eléctricas, región 07): el motor no está hecho a la medida de una."""

from __future__ import annotations

from fastapi.testclient import TestClient

ELECTRICAS = "alto-maule-electricas"
BASE = f"/api/estudio/licitaciones/{ELECTRICAS}"


def test_listado_trae_las_dos_licitaciones_y_la_nueva_carga(cliente: TestClient) -> None:
    listado = cliente.get("/api/estudio/licitaciones").json()
    assert [l["id"] for l in listado] == ["mirador-sanitarias", ELECTRICAS]
    assert all(l["ficticio"] for l in listado)

    lic = cliente.get(BASE).json()
    assert (lic["region"], lic["comuna"], lic["nombre"]) == ("07", "Talca", "Eléctricas")
    assert [c["oferente_corto"] for c in lic["cotizaciones"]] == [
        "Faradio", "Ohmnia", "Voltamar", "Ampere"]
    assert all(not c["avisos_lectura"] for c in lic["cotizaciones"])


def test_genera_hallazgos_variados_de_otra_especialidad(cliente: TestClient) -> None:
    hallazgos = cliente.get(f"{BASE}/hallazgos").json()
    vistos = {(h["tipo"], h["oferente_corto"], h["codigo"]) for h in hallazgos}
    assert vistos == {
        ("iva_o_moneda", "Faradio", None),  # cotizó con IVA incluido (se normaliza)
        ("iva_o_moneda", "Ampere", None),  # cotizó en UF (se normaliza)
        ("codigo_dudoso", "Ampere", "NB-CON-CU-040"),
        ("cantidad_baja", "Voltamar", "NB-CON-CU-025"),
        ("cantidad_baja", "Voltamar", "NB-ENC-CEN-000"),
        ("cantidad_alta", "Ampere", "NB-LUM-LED-018"),
        ("omision", "Voltamar", "NB-TIE-MAL-000"),
        ("precio_fuera_de_rango", "Ohmnia", "NB-TAB-DIS-000"),
        ("ficha_proveedor", "Voltamar", None),
        # condiciones comerciales (notas de cada cotización)
        ("exclusion", "Ampere", "NB-PRU-ELE-000"),
        ("validez_corta", "Voltamar", None),
        ("plazo_mayor", "Voltamar", None),
        ("anticipo_alto", "Ohmnia", None),
    }
    assert all(h["id"].startswith(f"{ELECTRICAS}-") for h in hallazgos)


def test_la_mas_barata_en_papel_no_gana_con_el_precio_ajustado(cliente: TestClient) -> None:
    filas = cliente.get(f"{BASE}/ranking?preset=precio").json()["oferentes"]
    por_precio = min(filas, key=lambda f: f["posicion_por_precio"])
    por_ajustado = min(filas, key=lambda f: f["posicion_ajustado"])
    assert por_precio["oferente_corto"] == "Voltamar"
    assert por_ajustado["oferente_corto"] == "Faradio"
    assert por_precio["ajustado"] > por_precio["ofertado"]


def test_agente_consulta_y_reiniciar_funcionan_en_la_nueva(cliente: TestClient) -> None:
    corrida = cliente.post(f"{BASE}/agente").json()
    assert corrida["modo"] == "guion"
    assert "Faradio Montajes queda primero" in corrida["recomendacion"]

    dudosa = next(h for h in cliente.get(f"{BASE}/hallazgos").json()
                  if h["tipo"] == "codigo_dudoso")
    assert cliente.post(f"{BASE}/hallazgos/{dudosa['id']}/consulta").status_code == 200
    cliente.post(f"/api/estudio/hallazgos/{dudosa['id']}/decision",
                 json={"decision": "confirmar"})
    cliente.post(f"{BASE}/adjudicacion", json={"oferente": "Faradio Montajes"})

    assert cliente.post(f"{BASE}/reiniciar").json() == {"ok": True}
    assert cliente.get(BASE).json()["adjudicacion"] is None
    assert {h["estado"] for h in cliente.get(f"{BASE}/hallazgos").json()} == {"pendiente"}
