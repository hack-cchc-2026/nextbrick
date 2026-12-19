"""POST/GET/DELETE /licitaciones: crear una licitación desde la web y usarla de punta a punta."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import LICITACION
from fastapi import FastAPI
from fastapi.testclient import TestClient
from nextbrick_estudio import licitaciones_creadas
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.modelos import ValorUF
from nextbrick_estudio.repositorio import RepositorioMemoria
from openpyxl import Workbook

BASE = "/api/estudio"
EJEMPLOS = Path(__file__).resolve().parents[1] / "ejemplos"
ITEMIZADO = EJEMPLOS / "itemizado-ejemplo.csv"
COTIZACION = EJEMPLOS / "cotizacion-ejemplo.csv"
DEMO = Path(__file__).resolve().parents[1] / "demo" / "mirador-sanitarias" / "cotizaciones"
CAMPOS = {"nombre": "Sanitarias Edificio Lircay", "obra": "Edificio Lircay",
          "region": "8", "especialidad": "Instalaciones sanitarias"}


def _cliente(servicio, limite_creaciones: LimitePorIP | None = None) -> TestClient:
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None,
                                    limite_subidas=LimitePorIP(maximo=100),
                                    limite_creaciones=limite_creaciones), prefix=BASE)
    return TestClient(app)


@pytest.fixture
def repo() -> RepositorioMemoria:
    return RepositorioMemoria()


@pytest.fixture
def cliente(uf: ValorUF, repo: RepositorioMemoria) -> TestClient:
    return _cliente(crear_servicio_demo(uf=uf, repo=repo))


def _crear(cliente: TestClient, nombre_archivo: str = "itemizado.csv",
           contenido: bytes | None = None, **campos: str):
    datos = ITEMIZADO.read_bytes() if contenido is None else contenido
    return cliente.post(f"{BASE}/licitaciones", data={**CAMPOS, **campos},
                        files={"itemizado": (nombre_archivo, datos, "text/csv")})


def _subir(cliente: TestClient, lic: str, oferente: str, archivo: Path = COTIZACION):
    return cliente.post(f"{BASE}/licitaciones/{lic}/cotizaciones", data={"oferente": oferente},
                        files={"archivo": (archivo.name, archivo.read_bytes(), "text/csv")})


def test_crear_lee_el_itemizado_y_marca_las_dudosas(cliente: TestClient) -> None:
    r = _crear(cliente)
    assert r.status_code == 201, r.text
    lic = r.json()
    assert lic["id"].startswith("sanitarias-edificio-lircay-")
    assert (lic["nombre"], lic["region"], lic["demo"], lic["criterio_mandante"]) == (
        "Sanitarias Edificio Lircay", "08", False, "equilibrado")
    assert lic["partidas"] == 13 and lic["partidas_dudosas"] == 1
    assert lic["dudosas"][0]["texto"] == "Tubería sanitaria tipo pesado"
    codigos = {p["codigo"] for p in lic["itemizado"]}
    assert {"NB-ALC-PVC-110", "NB-EXC-ZAN-000"} <= codigos  # por descripción y por código
    # región 08 sin histórico de la empresa: lo dice en vez de inventar un rango
    assert lic["precios"]["con_historico"] == 0 and lic["precios"]["sin_historico"] == 13
    assert "Sin histórico" in lic["precios"]["nota"]


def test_dos_licitaciones_con_el_mismo_nombre_tienen_ids_distintos(cliente: TestClient) -> None:
    assert _crear(cliente).json()["id"] != _crear(cliente).json()["id"]


def test_listado_trae_demo_y_creadas(cliente: TestClient) -> None:
    creada = _crear(cliente, criterio_mandante="precio").json()
    listado = cliente.get(f"{BASE}/licitaciones").json()
    por_id = {l["id"]: l for l in listado}
    assert por_id[LICITACION]["demo"] is True
    assert por_id[creada["id"]]["demo"] is False
    assert por_id[creada["id"]]["criterio_mandante"] == "precio"
    assert por_id[creada["id"]]["n_cotizaciones"] == 0
    assert listado[0]["id"] == LICITACION  # las demo primero


def test_flujo_completo_sobre_la_licitacion_creada(cliente: TestClient) -> None:
    lic = _crear(cliente).json()["id"]
    url = f"{BASE}/licitaciones/{lic}"
    assert cliente.get(url).json()["n_cotizaciones"] == 0
    # sin cotizaciones, el único hallazgo es la línea dudosa del itemizado
    assert [h["oferente"] for h in cliente.get(f"{url}/hallazgos").json()] == [
        licitaciones_creadas.OFERENTE_ITEMIZADO]

    r = _subir(cliente, lic, "Montajes Quebrada Verde")
    assert r.status_code == 200, r.text
    assert r.json()["corrida_agente"]["modo"] == "guion"
    assert _subir(cliente, lic, "Hidro Norte", DEMO / "HN-2291.csv").status_code == 200
    assert _subir(cliente, lic, "Sanitaria Cordillera",
                  DEMO / "COT-SC-2026-118.xlsx").status_code == 200

    hallazgos = cliente.get(f"{url}/hallazgos").json()
    assert hallazgos and all(h["id"].startswith(f"{lic}-") for h in hallazgos)
    tipos = {h["tipo"] for h in hallazgos}
    assert "precio_fuera_de_rango" not in tipos  # sin histórico en la región: no hay rango
    ranking = cliente.get(f"{url}/ranking?preset=precio").json()
    assert {o["oferente"] for o in ranking["oferentes"]} == {
        "Montajes Quebrada Verde", "Hidro Norte", "Sanitaria Cordillera"}
    h = hallazgos[0]
    decidido = cliente.post(f"{BASE}/hallazgos/{h['id']}/decision",
                            json={"decision": "descartar"})
    assert decidido.status_code == 200 and decidido.json()["estado"] == "descartada"
    assert cliente.post(f"{url}/hallazgos/{h['id']}/consulta").status_code in (200, 422)
    adj = cliente.post(f"{url}/adjudicacion", json={"oferente": "Hidro Norte"})
    assert adj.status_code == 200
    assert cliente.get(url).json()["adjudicacion"]["oferente"] == "Hidro Norte"
    assert cliente.get(f"{url}/cuadro.xlsx").status_code == 200


def test_otra_instancia_ve_la_licitacion_creada(uf: ValorUF, repo: RepositorioMemoria) -> None:
    """En serverless la crea una instancia y la usa otra: vive en el repositorio."""
    una = _cliente(crear_servicio_demo(uf=uf, repo=repo))
    otra = _cliente(crear_servicio_demo(uf=uf, repo=repo))
    lic = _crear(una).json()["id"]
    assert otra.get(f"{BASE}/licitaciones/{lic}").status_code == 200
    assert _subir(otra, lic, "Montajes Quebrada Verde").status_code == 200
    assert una.get(f"{BASE}/licitaciones/{lic}").json()["n_cotizaciones"] == 1


def test_borrar_solo_las_creadas(cliente: TestClient) -> None:
    lic = _crear(cliente).json()["id"]
    _subir(cliente, lic, "Montajes Quebrada Verde")
    assert cliente.delete(f"{BASE}/licitaciones/{lic}").json() == {"ok": True, "id": lic,
                                                                "borro_cierre": False}
    assert cliente.get(f"{BASE}/licitaciones/{lic}").status_code == 404
    assert lic not in {l["id"] for l in cliente.get(f"{BASE}/licitaciones").json()}
    assert cliente.delete(f"{BASE}/licitaciones/{lic}").status_code == 404
    assert cliente.delete(f"{BASE}/licitaciones/{LICITACION}").status_code == 403
    assert cliente.get(f"{BASE}/licitaciones/{LICITACION}").status_code == 200


def test_itemizado_xlsx_solo_con_codigos(cliente: TestClient, tmp_path: Path) -> None:
    libro = Workbook()
    hoja = libro.active
    for fila in (("Código", "Unidad", "Cantidad"), ("NB-EXC-ZAN-000", "m3", 100),
                 ("NB-ALC-PVC-110", "m", 50)):
        hoja.append(fila)
    ruta = tmp_path / "itemizado.xlsx"
    libro.save(ruta)
    r = _crear(cliente, "itemizado.xlsx", ruta.read_bytes(), region="05")
    assert r.status_code == 201, r.text
    assert {p["codigo"] for p in r.json()["itemizado"]} == {"NB-EXC-ZAN-000", "NB-ALC-PVC-110"}
    assert r.json()["precios"]["con_historico"] == 2 and r.json()["precios"]["nota"] is None


@pytest.mark.parametrize("campos", [
    {"nombre": "ab"}, {"nombre": "x" * 121}, {"nombre": "   "}, {"region": "17"},
    {"region": "XX"}, {"region": ""}, {"criterio_mandante": "barato"}, {"obra": "o" * 200},
])
def test_campos_invalidos_dan_400(cliente: TestClient, campos: dict[str, str]) -> None:
    r = _crear(cliente, **campos)
    assert r.status_code == 400, r.text
    assert r.json()["detail"]


@pytest.mark.parametrize(("region", "codigo"), [
    ("RM", "13"), ("Región Metropolitana", "13"), ("metropolitana", "13"), ("XIII", "13"),
    ("13", "13"), ("7", "07"), ("Biobío", "08"), ("V", "05"), ("Región de Ñuble", "16"),
])
def test_region_acepta_alias_y_guarda_el_codigo(cliente: TestClient, region: str,
                                                codigo: str) -> None:
    r = _crear(cliente, region=region)
    assert r.status_code == 201, r.text
    assert r.json()["region"] == codigo


def test_region_desconocida_explica_que_acepta(cliente: TestClient) -> None:
    r = _crear(cliente, region="Región de Narnia")
    assert r.status_code == 400
    assert "XIII" in r.json()["detail"] and "01 a 16" in r.json()["detail"]


def test_archivo_invalido(cliente: TestClient) -> None:
    assert _crear(cliente, "itemizado.pdf").status_code == 400
    assert cliente.post(f"{BASE}/licitaciones", data=CAMPOS).status_code == 400
    assert _crear(cliente, contenido=b"").status_code == 400
    grande = b"a;b\n" * (licitaciones_creadas.MAX_BYTES // 4 + 1)
    r = _crear(cliente, contenido=grande)
    assert r.status_code == 413 and "4 MB" in r.json()["detail"]
    sin_tabla = _crear(cliente, contenido=b"hola;mundo\n1;2\n")
    assert sin_tabla.status_code == 422
    assert cliente.get(f"{BASE}/licitaciones").json()[-1]["demo"] is True  # no se guardó nada


def test_formulario_de_inversion_sin_partidas_de_obra_da_422(cliente: TestClient) -> None:
    """Planilla de «inversión inicial» de una concesión (solo «ITEM» y «Valor BRUTO», sin unidad
    ni cantidad): no es un itemizado de obra y se rechaza con 422, sin guardar nada."""
    contenido = ("ANEXO N°15;;;\nITEMIZADO INVERSIÓN INICIAL;;;\nITEM;;;Valor BRUTO\n"
                 "Techo exterior policarbonato;;;\nMesón cafetería interior;;;\nTOTAL;;;\n")
    r = _crear(cliente, contenido=contenido.encode())
    assert r.status_code == 422 and "encabezado" in r.json()["detail"]
    assert cliente.get(f"{BASE}/licitaciones").json()[-1]["demo"] is True


def test_limite_de_creaciones_por_ip(uf: ValorUF) -> None:
    cliente = _cliente(crear_servicio_demo(uf=uf), LimitePorIP(maximo=2))
    assert [_crear(cliente).status_code for _ in range(3)] == [201, 201, 429]
    assert licitaciones_creadas.MAX_CREACIONES_POR_MINUTO == 5


def test_crear_y_borrar_quedan_en_la_auditoria_con_su_autor(cliente: TestClient) -> None:
    creada = cliente.post(f"{BASE}/licitaciones", data={**CAMPOS, "autor": "NDV"},
                          files={"itemizado": ("itemizado.csv", ITEMIZADO.read_bytes(),
                                               "text/csv")})
    assert creada.status_code == 201
    lic = creada.json()["id"]
    assert cliente.request("DELETE", f"{BASE}/licitaciones/{lic}",
                           headers={"X-Autor": "FM"}).status_code == 200
    eventos = [e for e in cliente.get(f"{BASE}/auditoria").json() if e["licitacion_id"] == lic]
    assert [(e["accion"], e["autor"]) for e in eventos] == [
        ("crear_licitacion", "NDV"), ("borrar_licitacion", "FM")]
    assert eventos[0]["despues"]["nombre"] == CAMPOS["nombre"]
    assert eventos[1]["antes"]["nombre"] == CAMPOS["nombre"]


def test_borrar_con_autor_en_el_cuerpo_y_sin_autor_queda_sin_nombre(cliente: TestClient) -> None:
    a = _crear(cliente).json()["id"]
    b = _crear(cliente, nombre="Otra licitación").json()["id"]
    assert cliente.request("DELETE", f"{BASE}/licitaciones/{a}",
                           json={"autor": "GB"}).status_code == 200
    assert cliente.delete(f"{BASE}/licitaciones/{b}").status_code == 200
    autores = {(e["licitacion_id"], e["accion"]): e["autor"]
               for e in cliente.get(f"{BASE}/auditoria").json()}
    assert autores[(a, "crear_licitacion")] == "sin nombre"
    assert autores[(a, "borrar_licitacion")] == "GB"
    assert autores[(b, "borrar_licitacion")] == "sin nombre"


def test_borrar_una_demo_no_deja_evento(cliente: TestClient) -> None:
    assert cliente.delete(f"{BASE}/licitaciones/{LICITACION}").status_code == 403
    assert not [e for e in cliente.get(f"{BASE}/auditoria").json()
                if e["accion"] == "borrar_licitacion"]


# --- líneas dudosas del itemizado como hallazgos `codigo_dudoso` ----------------------------

LINEA_PARECIDA = ";Cañeria pvc 110 sanitaria;m;10\n"  # sugerencia local NB-ALC-PVC-110, dudosa


def _dudosos_itemizado(cliente: TestClient, lic: str) -> list[dict]:
    return [h for h in cliente.get(f"{BASE}/licitaciones/{lic}/hallazgos").json()
            if h["tipo"] == "codigo_dudoso"
            and h["oferente"] == licitaciones_creadas.OFERENTE_ITEMIZADO]


def test_linea_dudosa_del_itemizado_es_un_hallazgo_codigo_dudoso(cliente: TestClient) -> None:
    lic = _crear(cliente).json()["id"]
    hallazgos = _dudosos_itemizado(cliente, lic)
    assert len(hallazgos) == 1
    h = hallazgos[0]
    assert h["id"].startswith(f"{lic}-codigo_dudoso-")
    assert (h["paso"], h["estado"], h["codigo"]) == ("03", "pendiente", None)
    assert h["texto_original"] == "Tubería sanitaria tipo pesado"
    assert h["valor"] == 300 and h["unidad"] == "ML" and h["fuente"]["fila"] == 16
    assert "línea del itemizado" in h["fuentes"][0]["texto"].lower()
    assert "sinonimo_aprendido" in h  # misma forma que los dudosos de las cotizaciones
    # no hay oferente a quien consultar
    url = f"{BASE}/licitaciones/{lic}/hallazgos/{h['id']}/consulta"
    assert cliente.post(url).status_code == 422


def test_confirmar_la_linea_dudosa_del_itemizado_la_suma_a_la_comparacion(
        cliente: TestClient) -> None:
    contenido = ITEMIZADO.read_bytes() + LINEA_PARECIDA.encode()
    lic = _crear(cliente, contenido=contenido).json()["id"]
    url = f"{BASE}/licitaciones/{lic}"
    h = next(h for h in _dudosos_itemizado(cliente, lic)
             if h["texto_original"] == "Cañeria pvc 110 sanitaria")
    assert h["codigo"] == "NB-ALC-PVC-110"
    carga = cliente.put(f"{url}/presupuesto",
                        json=[{"codigo": "NB-ALC-PVC-110", "pu_estimado_clp": 1000}])
    assert carga.status_code == 200, carga.text
    antes = cliente.get(url).json()["presupuesto"]["total"]

    decidido = cliente.post(f"{BASE}/hallazgos/{h['id']}/decision",
                            json={"decision": "confirmar"})
    assert decidido.status_code == 200 and decidido.json()["estado"] == "confirmada"
    assert cliente.get(url).json()["presupuesto"]["total"] == antes + 10 * 1000
    confirmado = next(x for x in _dudosos_itemizado(cliente, lic) if x["id"] == h["id"])
    assert confirmado["estado"] == "confirmada"  # el hallazgo sigue, ya decidido

    cliente.post(f"{BASE}/hallazgos/{h['id']}/decision", json={"decision": "descartar"})
    assert cliente.get(url).json()["presupuesto"]["total"] == antes


def test_las_demo_no_suman_hallazgos_de_itemizado(cliente: TestClient) -> None:
    assert _dudosos_itemizado(cliente, LICITACION) == []


# --- `demo` y `partidas` en el detalle ------------------------------------------------------

def test_detalle_trae_demo_y_partidas_como_el_listado(cliente: TestClient) -> None:
    creada = _crear(cliente).json()["id"]
    listado = {l["id"]: l for l in cliente.get(f"{BASE}/licitaciones").json()}
    for lic in (LICITACION, creada):
        detalle = cliente.get(f"{BASE}/licitaciones/{lic}").json()
        assert (detalle["demo"], detalle["partidas"]) == (
            listado[lic]["demo"], listado[lic]["partidas"])
    assert cliente.get(f"{BASE}/licitaciones/{LICITACION}").json()["demo"] is True
    detalle_creada = cliente.get(f"{BASE}/licitaciones/{creada}").json()
    assert detalle_creada["demo"] is False and detalle_creada["partidas"] == 13


REALES = Path(__file__).resolve().parents[1] / "ejemplos" / "reales"


@pytest.mark.parametrize("carpeta", ["892-6-LE25", "892-8-LE25", "892-10-CO25"])
def test_itemizado_real_con_descripciones_largas_y_comas_se_crea(cliente: TestClient,
                                                                 carpeta: str) -> None:
    """Itemizados reales con descripciones de cientos de caracteres llenas de comas daban 422
    (el Sniffer elegía «,» como separador); se arregló en #172 y aquí queda fijado."""
    archivo = REALES / carpeta / "itemizado.csv"
    filas = len(archivo.read_text(encoding="utf-8").splitlines()) - 2
    r = _crear(cliente, contenido=archivo.read_bytes())
    assert r.status_code == 201, r.text
    assert r.json()["partidas"] + r.json()["partidas_dudosas"] == filas


CATALOGO_REPETIDO = """Código;Nombre;Unidad;Especialidad;Sinónimos
NB-RL-L900-001;Pack 20 fijaciones dobles para cercos;un;obra-civil;Línea 1 prueba
NB-RL-L900-002;Clavos corrientes de 4 pulgadas;kg;obra-civil;Línea 2 prueba
NB-RL-L900-003;Pack 20 fijaciones dobles para cercos;un;obra-civil;Línea 3 prueba
"""
ITEMIZADO_REPETIDO = """Código;Descripción;Unidad;Cantidad
NB-RL-L900-001;Pack 20 fijaciones dobles para cercos;un;10
NB-RL-L900-002;Clavos corrientes de 4 pulgadas;kg;5
NB-RL-L900-003;Pack 20 fijaciones dobles para cercos;un;4
"""


def _oferta_repetida(pu: int) -> bytes:
    return ("Ítem;Descripción;Unidad;Cantidad;Precio unitario;Total\n"
            f"1;Pack 20 fijaciones dobles para cercos;un;10;{pu};{10 * pu}\n"
            "2;Clavos corrientes de 4 pulgadas;kg;5;1500;7500\n"
            f"3;Pack 20 fijaciones dobles para cercos;un;4;{pu};{4 * pu}\n").encode()


def test_descripcion_repetida_en_el_itemizado_no_da_omisiones_falsas(
        cliente: TestClient) -> None:
    """Real (3017-63-LE25): el itemizado repite la descripción en dos líneas y cada oferta
    completa salía con omisión en una de ellas (las dos líneas caían en el mismo código)."""
    r = cliente.post(f"{BASE}/catalogo/importar",
                     files={"archivo": ("catalogo.csv", CATALOGO_REPETIDO.encode(), "text/csv")})
    assert r.status_code == 200 and r.json()["agregadas"] == 3, r.text
    creada = _crear(cliente, contenido=ITEMIZADO_REPETIDO.encode())
    assert creada.status_code == 201 and creada.json()["partidas"] == 3, creada.text
    lic = creada.json()["id"]
    for k, oferente in enumerate(("Ferretería Uno", "Ferretería Dos", "Ferretería Tres")):
        r = cliente.post(f"{BASE}/licitaciones/{lic}/cotizaciones", data={"oferente": oferente},
                         files={"archivo": ("cot.csv", _oferta_repetida(2000 + k), "text/csv")})
        assert r.status_code == 200, r.text
    hallazgos = cliente.get(f"{BASE}/licitaciones/{lic}/hallazgos").json()
    assert [h for h in hallazgos if h["tipo"] in ("omision", "cantidad_baja", "cantidad_alta")] == []


def test_itemizado_con_unidades_sin_equivalente_no_rompe_hallazgos(cliente: TestClient) -> None:
    """Itemizados reales de Mercado Público traen «Saco», «Par» o «Tineta»: quedan sin unidad
    canónica y los hallazgos igual responden (antes: 500 al armar los precios en UF)."""
    itemizado = ("Ítem;Descripción;Unidad;Cantidad\n1;Cemento Polpaico saco 25 kilos;Saco;14\n"
                 "2;Rodilleras gel PVC;Par;10\n3;Sello asfáltico tipo C;Tineta;2\n").encode()
    r = _crear(cliente, contenido=itemizado)
    assert r.status_code == 201, r.text
    assert cliente.get(f"{BASE}/licitaciones/{r.json()['id']}/hallazgos").status_code == 200
