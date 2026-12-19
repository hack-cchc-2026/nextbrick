"""Catálogo de partidas administrable por API: agregar, ajustar, borrar e importar sin tocar
código, y que lo agregado se use al normalizar cotizaciones subidas e itemizados."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import LICITACION
from fastapi import FastAPI
from fastapi.testclient import TestClient

from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.catalogo import generar_codigo
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.modelos import ValorUF
from nextbrick_estudio.pipeline import Recursos
from nextbrick_estudio.servicio import Servicio

BASE = "/api/estudio"
LIC = f"{BASE}/licitaciones/{LICITACION}"
DEMOS = (LICITACION, "alto-maule-electricas")
EJEMPLO = Path(__file__).resolve().parents[1] / "ejemplos" / "cotizacion-ejemplo.csv"
OFERENTE = "Terminaciones del Sur"
TEXTO_PORCELANATO = "Porcelanato rectificado 60x60 piso baños"
PORCELANATO = {"nombre": "Porcelanato 60x60 piso", "unidad": "m2",
               "especialidad": "Terminaciones", "sinonimos": [TEXTO_PORCELANATO],
               "autor": "NdV"}


@pytest.fixture
def servicio(uf: ValorUF) -> Servicio:
    return crear_servicio_demo(uf=uf)


@pytest.fixture
def cliente(servicio: Servicio) -> TestClient:
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None,
                                    limite_subidas=LimitePorIP(maximo=100),
                                    limite_agente=LimitePorIP(maximo=100),
                                    limite_catalogo=LimitePorIP(maximo=100),
                                    limite_creaciones=LimitePorIP(maximo=100)), prefix=BASE)
    return TestClient(app)


def _cotizacion_con(linea: str) -> bytes:
    """El ejemplo de subida con una línea más, justo antes del total."""
    texto = EJEMPLO.read_text(encoding="utf-8")
    return texto.replace("TOTAL NETO", f"{linea}\nTOTAL NETO").encode("utf-8")


def _subir(cliente: TestClient, contenido: bytes, oferente: str = OFERENTE):
    return cliente.post(f"{LIC}/cotizaciones", data={"oferente": oferente},
                        files={"archivo": ("cot.csv", contenido, "text/csv")})


def _agregar(cliente: TestClient, **cambios: object) -> dict:
    r = cliente.post(f"{BASE}/catalogo", json={**PORCELANATO, **cambios})
    assert r.status_code == 201, r.text
    return r.json()


def _codigo_de_linea(servicio: Servicio, oferente: str, texto: str) -> tuple[str | None, bool]:
    cot = next(c for c in servicio.resultado(LICITACION).cotizaciones if c.oferente == oferente)
    linea = next(l for l in cot.lineas if l.cruda.descripcion == texto)
    return linea.codigo, linea.dudosa


# --- listar ------------------------------------------------------------------------------

def test_lista_el_catalogo_base_con_especialidad_y_respaldos(cliente: TestClient) -> None:
    r = cliente.get(f"{BASE}/catalogo")
    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["total"] == 29 and {"sanitarias", "electricas"} <= set(cuerpo["especialidades"])
    pvc = next(p for p in cuerpo["partidas"] if p["codigo"] == "NB-ALC-PVC-110")
    assert pvc["especialidad"] == "sanitarias" and pvc["origen"] == "base"
    assert pvc["unidad"] == "m" and pvc["n_sinonimos"] >= 1 and pvc["tiene_historico"] is True
    assert isinstance(pvc["referencia_publica"], bool)
    assert "m2" in cuerpo["unidades_validas"]


def test_filtra_por_especialidad_y_texto(cliente: TestClient) -> None:
    electricas = cliente.get(f"{BASE}/catalogo", params={"especialidad": "Eléctricas"}).json()
    assert electricas["total"] > 0
    assert all(p["especialidad"] == "electricas" for p in electricas["partidas"])
    pvc = cliente.get(f"{BASE}/catalogo", params={"q": "pvc 110"}).json()
    assert [p["codigo"] for p in pvc["partidas"]] == ["NB-ALC-PVC-110"]


# --- agregar y usar ----------------------------------------------------------------------

def test_partida_agregada_con_sinonimo_normaliza_una_cotizacion_subida(
        cliente: TestClient, servicio: Servicio) -> None:
    partida = _agregar(cliente)
    assert partida["codigo"] == "NB-TER-POR-060"  # generado: terminaciones, porcelanato, 60
    assert partida["origen"] == "agregada" and partida["especialidad"] == "terminaciones"
    assert partida["n_sinonimos"] >= 2  # su nombre y el sinónimo
    r = _subir(cliente, _cotizacion_con(f"{TEXTO_PORCELANATO};m2;320;24.500,00;7.840.000"))
    assert r.status_code == 200, r.text
    assert _codigo_de_linea(servicio, OFERENTE, TEXTO_PORCELANATO) == ("NB-TER-POR-060", False)


def test_sin_la_partida_la_misma_linea_queda_dudosa(cliente: TestClient,
                                                    servicio: Servicio) -> None:
    _subir(cliente, _cotizacion_con(f"{TEXTO_PORCELANATO};m2;320;24.500,00;7.840.000"))
    codigo, dudosa = _codigo_de_linea(servicio, OFERENTE, TEXTO_PORCELANATO)
    assert dudosa is True and codigo is None


def test_partida_agregada_se_usa_al_crear_una_licitacion(cliente: TestClient) -> None:
    _agregar(cliente)
    itemizado = "Descripción;Unidad;Cantidad\nPorcelanato 60x60 piso;m2;300\n"
    r = cliente.post(f"{BASE}/licitaciones", data={
        "nombre": "Terminaciones torre A", "obra": "Mirador", "region": "05",
        "especialidad": "Terminaciones"},
        files={"itemizado": ("itemizado.csv", itemizado.encode(), "text/csv")})
    assert r.status_code in (200, 201), r.text
    assert [p["codigo"] for p in r.json()["itemizado"]] == ["NB-TER-POR-060"]


def test_codigo_dado_y_validaciones(cliente: TestClient) -> None:
    ok = _agregar(cliente, codigo="nb-ter-cer-000", nombre="Cerámica muro", sinonimos=[])
    assert ok["codigo"] == "NB-TER-CER-000"
    repetido = cliente.post(f"{BASE}/catalogo", json={**PORCELANATO, "codigo": "NB-ALC-PVC-110"})
    assert repetido.status_code == 409
    unidad = cliente.post(f"{BASE}/catalogo", json={**PORCELANATO, "unidad": "barriles"})
    assert unidad.status_code == 422 and "Unidad" in unidad.json()["detail"]
    formato = cliente.post(f"{BASE}/catalogo", json={**PORCELANATO, "codigo": "TER-1"})
    assert formato.status_code == 422
    sin_esp = cliente.post(f"{BASE}/catalogo", json={**PORCELANATO, "especialidad": ""})
    assert sin_esp.status_code == 422


def test_generar_codigo_sin_medida_toma_el_siguiente_correlativo_libre(
        recursos: Recursos) -> None:
    cfg = recursos.config
    catalogo = dict(recursos.catalogo)
    primero = generar_codigo("Losa de hormigón", "estructura", catalogo, cfg)
    assert primero == "NB-EST-LOS-001"  # nunca 000
    catalogo = {**catalogo, primero: recursos.catalogo["NB-ALC-PVC-110"]}
    assert generar_codigo("Losa de hormigón", "estructura", catalogo, cfg) == "NB-EST-LOS-002"
    assert generar_codigo("Cámara de inspección", "sanitarias", catalogo, cfg).endswith("-001")
    assert generar_codigo("Ducto 250 mm", "Climatización", catalogo, cfg) == "NB-CLI-DUC-250"


def test_unidad_ml_se_guarda_como_m(cliente: TestClient) -> None:
    assert _agregar(cliente, nombre="Guardapolvo MDF", unidad="ml", sinonimos=[])["unidad"] == "m"


# --- ajustar y borrar --------------------------------------------------------------------

def test_base_solo_cambia_el_nombre_visible(cliente: TestClient) -> None:
    r = cliente.patch(f"{BASE}/catalogo/NB-ALC-PVC-110",
                      json={"nombre": "Tubo PVC 110 alcantarillado"})
    assert r.status_code == 200
    assert r.json()["nombre"] == "Tubo PVC 110 alcantarillado"
    assert r.json()["codigo"] == "NB-ALC-PVC-110" and r.json()["origen"] == "base"
    unidad = cliente.patch(f"{BASE}/catalogo/NB-ALC-PVC-110", json={"unidad": "un"})
    assert unidad.status_code == 403
    assert cliente.delete(f"{BASE}/catalogo/NB-ALC-PVC-110").status_code == 403


def test_volver_al_nombre_original_quita_la_marca_de_corregido(cliente: TestClient) -> None:
    url = f"{BASE}/catalogo/NB-ALC-PVC-110"
    original = cliente.get(url).json()
    assert original["autor"] is None
    corregida = cliente.patch(url, json={"nombre": "Tubo PVC 110 alcantarillado",
                                         "autor": "Felipe"}).json()
    assert corregida["autor"] == "Felipe"
    r = cliente.patch(url, json={"nombre": f"  {original['nombre']} ", "autor": "Felipe"})
    assert r.status_code == 200, r.text
    assert r.json()["nombre"] == original["nombre"] and r.json()["autor"] is None
    assert r.json()["origen"] == "base"
    assert cliente.get(url).json() == original
    eventos = [e for e in cliente.get(f"{BASE}/auditoria").json()
               if e["accion"] == "actualizar_partida"]
    assert eventos[-1]["despues"]["nombre"] == original["nombre"]


def test_agregada_cambia_nombre_y_unidad(cliente: TestClient) -> None:
    codigo = _agregar(cliente)["codigo"]
    r = cliente.patch(f"{BASE}/catalogo/{codigo}", json={"nombre": "Porcelanato 60x60",
                                                          "unidad": "un"})
    assert r.status_code == 200 and r.json()["unidad"] == "un"


def test_no_se_puede_borrar_una_partida_en_uso(cliente: TestClient) -> None:
    codigo = _agregar(cliente)["codigo"]
    _subir(cliente, _cotizacion_con(f"{TEXTO_PORCELANATO};m2;320;24.500,00;7.840.000"))
    r = cliente.delete(f"{BASE}/catalogo/{codigo}")
    assert r.status_code == 409
    usos = r.json()["detail"]["usos"]
    assert usos["lineas"] == [{"licitacion_id": LICITACION, "lineas": 1}]
    assert cliente.get(f"{BASE}/catalogo/{codigo}").status_code == 200


def test_borrar_una_agregada_sin_uso(cliente: TestClient) -> None:
    codigo = _agregar(cliente)["codigo"]
    r = cliente.delete(f"{BASE}/catalogo/{codigo}")
    assert r.status_code == 200 and r.json()["sinonimos_borrados"] == 1
    assert cliente.get(f"{BASE}/catalogo/{codigo}").status_code == 404
    assert cliente.delete(f"{BASE}/catalogo/{codigo}").status_code == 404


def test_cada_cambio_queda_en_la_auditoria(cliente: TestClient) -> None:
    codigo = _agregar(cliente)["codigo"]
    cliente.patch(f"{BASE}/catalogo/{codigo}", json={"nombre": "Porcelanato"},
                  headers={"X-Autor": "FM"})
    cliente.delete(f"{BASE}/catalogo/{codigo}")
    eventos = [e for e in cliente.get(f"{BASE}/auditoria").json() if e["objetivo"] == codigo]
    assert [e["accion"] for e in eventos] == ["agregar_partida", "actualizar_partida",
                                              "borrar_partida"]
    assert eventos[0]["autor"] == "NdV" and eventos[1]["autor"] == "FM"
    assert eventos[1]["antes"]["nombre"] == PORCELANATO["nombre"]
    assert eventos[2]["despues"] is None


def test_rate_limit_en_escrituras(servicio: Servicio) -> None:
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, limite_catalogo=LimitePorIP(maximo=1)),
                       prefix=BASE)
    cliente = TestClient(app)
    assert cliente.post(f"{BASE}/catalogo", json=PORCELANATO).status_code == 201
    assert cliente.post(f"{BASE}/catalogo", json=PORCELANATO).status_code == 429


# --- importar ----------------------------------------------------------------------------

CSV_IMPORTACION = """código;nombre;unidad;especialidad;sinónimos
;Pintura esmalte al agua;m2;Terminaciones;"Esmalte al agua muros;Pintura muros interiores"
NB-EST-HOR-025;Hormigón H25;m3;Estructura;Hormigon G25
;Cielo falso volcanita;barriles;Terminaciones;
NB-ALC-PVC-110;Tubo PVC 110;m;Sanitarias;Tubo PVC sanitario 110
;;m2;Terminaciones;
"""


def test_importar_csv_con_filas_malas(cliente: TestClient) -> None:
    r = cliente.post(f"{BASE}/catalogo/importar",
                     files={"archivo": ("catalogo.csv", CSV_IMPORTACION.encode(), "text/csv")})
    assert r.status_code == 200, r.text
    cuerpo = r.json()
    assert cuerpo["agregadas"] == 2 and cuerpo["actualizadas"] == 1
    assert [d["fila"] for d in cuerpo["dudosas"]] == [4, 6]
    assert "Unidad" in cuerpo["dudosas"][0]["motivo"]
    partidas = {p["codigo"]: p for p in cliente.get(f"{BASE}/catalogo").json()["partidas"]}
    assert partidas["NB-TER-PIN-001"]["origen"] == "agregada"
    assert partidas["NB-EST-HOR-025"]["especialidad"] == "estructura"
    assert partidas["NB-ALC-PVC-110"]["nombre"] == "Tubo PVC 110"
    assert partidas["NB-ALC-PVC-110"]["origen"] == "base"
    sinonimos = {s["texto_normalizado"]: s["codigo"]
                 for s in cliente.get(f"{BASE}/sinonimos").json()["aprendidos"]}
    assert sinonimos["pintura muros interiores"] == "NB-TER-PIN-001"
    assert sinonimos["hormigon g25"] == "NB-EST-HOR-025"


def test_importar_csv_con_punto_y_coma_y_comas_en_el_nombre(cliente: TestClient) -> None:
    """Modelado en estudio/ejemplos/reales/1237849-9-LR25: el nombre trae más comas que
    puntos y comas tiene la fila, y antes la coma ganaba como separador (422)."""
    nombre = ("Centro comunitario modular de 50 m², terraza de 40 m², accesibilidad universal, "
              "climatización, baños químicos, mobiliario, red eléctrica e internet")
    contenido = "Código;Nombre;Unidad;Especialidad;Sinónimos\n" + "".join(
        f"NB-RL-L42-00{n};{nombre} {n};un;obra-civil;Línea {n}\n" for n in range(1, 4))
    r = cliente.post(f"{BASE}/catalogo/importar",
                     files={"archivo": ("catalogo.csv", contenido.encode(), "text/csv")})
    assert r.status_code == 200, r.text
    assert r.json()["agregadas"] == 3
    partidas = {p["codigo"]: p for p in cliente.get(f"{BASE}/catalogo").json()["partidas"]}
    assert partidas["NB-RL-L42-001"]["nombre"] == f"{nombre} 1"


def test_importar_dos_veces_no_duplica(cliente: TestClient) -> None:
    archivo = {"archivo": ("catalogo.csv", CSV_IMPORTACION.encode(), "text/csv")}
    cliente.post(f"{BASE}/catalogo/importar", files=archivo)
    r = cliente.post(f"{BASE}/catalogo/importar",
                     files={"archivo": ("catalogo.csv", CSV_IMPORTACION.encode(), "text/csv")})
    assert r.json()["agregadas"] == 0
    assert cliente.get(f"{BASE}/catalogo").json()["total"] == 31


def test_importar_sin_tabla_o_sin_archivo(cliente: TestClient) -> None:
    sin_tabla = cliente.post(f"{BASE}/catalogo/importar",
                             files={"archivo": ("x.csv", b"hola;chao\n1;2\n", "text/csv")})
    assert sin_tabla.status_code == 422
    assert cliente.post(f"{BASE}/catalogo/importar").status_code == 400
    pdf = cliente.post(f"{BASE}/catalogo/importar",
                       files={"archivo": ("x.pdf", b"%PDF", "application/pdf")})
    assert pdf.status_code == 400


# --- la demo no cambia -------------------------------------------------------------------

def test_las_demo_no_cambian_al_agregar_partidas(cliente: TestClient) -> None:
    def foto() -> dict:
        return {lic: (cliente.get(f"{BASE}/licitaciones/{lic}/hallazgos").json(),
                      cliente.get(f"{BASE}/licitaciones/{lic}/ranking").json())
                for lic in DEMOS}

    antes = foto()
    _agregar(cliente)
    cliente.post(f"{BASE}/catalogo/importar",
                 files={"archivo": ("catalogo.csv", CSV_IMPORTACION.replace(
                     "NB-ALC-PVC-110;Tubo PVC 110;m;Sanitarias;Tubo PVC sanitario 110\n", ""
                 ).encode(), "text/csv")})
    assert foto() == antes


NOMBRE_LARGO = ("Contrato de servicio de mantenimiento, reparación y obras menores para las "
                "viviendas fiscales, casas comando y dependencias de la zona ubicadas en la "
                "comuna de Victoria. Línea 1")  # 170 caracteres, como en Mercado Público


def test_nombre_largo_de_mercado_publico_entra_al_catalogo(cliente: TestClient) -> None:
    """Las descripciones reales de Mercado Público pasan de 120 caracteres: antes la fila
    quedaba dudosa, la partida fuera del catálogo y cada oferta la marcaba «código dudoso»."""
    assert 120 < len(NOMBRE_LARGO) <= 500
    csv = f"código;nombre;unidad;especialidad;sinónimos\n;{NOMBRE_LARGO};un;Terminaciones;\n"
    r = cliente.post(f"{BASE}/catalogo/importar",
                     files={"archivo": ("catalogo.csv", csv.encode(), "text/csv")})
    assert r.status_code == 200, r.text
    assert r.json()["agregadas"] == 1 and r.json()["dudosas"] == []
    assert _agregar(cliente, nombre=NOMBRE_LARGO + " bis", sinonimos=[])["nombre"].endswith("bis")


def test_nombre_sobre_el_tope_sigue_rechazado(cliente: TestClient) -> None:
    r = cliente.post(f"{BASE}/catalogo", json={**PORCELANATO, "nombre": "x" * 501})
    assert r.status_code == 422 and "500" in r.json()["detail"]
