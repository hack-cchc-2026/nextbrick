"""Licitación creada sin catálogo: partidas locales y ofertas emparejadas (`emparejar_local`).

Itemizados y ofertas sintéticos: descripciones que el catálogo Brickies no conoce, como las de
una licitación pública real.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from nextbrick_estudio import emparejar_local
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.emparejar_local import PREFIJO_LOCAL, con_codigos_locales, emparejar
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.modelos import (
    Cotizacion, Linea, LineaCruda, Metodo, Origen, Recepcion, TipoLinea, ValorUF,
)
from nextbrick_estudio.repositorio import RepositorioMemoria

BASE = "/api/estudio"
ITEMIZADO_CATALOGO = Path(__file__).resolve().parents[1] / "ejemplos" / "itemizado-ejemplo.csv"
ITEMIZADO = """Ítem;Descripción;Unidad;Cantidad
1.1;Escarpe y despeje de terreno natural en zona de juegos;m2;300
1.2;Provisión e instalación de escaño de madera nativa con anclaje;un;12
1.3;Pintura esmalte al agua en muros perimetrales de multicancha;m2;450
1.4;Cierre provisorio perimetral con malla raschel;m;40
"""


def _oferta(precios: tuple[int, int, int, int], *, con_item: bool = True,
            textos: tuple[str, ...] | None = None) -> bytes:
    textos = textos or ("ESCARPE Y DESPEJE DE TERRENO NATURAL EN ZONA DE JUEGOS",
                        "Provision e instalacion de escaño de madera nativa con anclajes",
                        "Pintura esmalte al agua en muros perimetrales de la multicancha",
                        "Cierre provisorio perimetral con malla raschel")
    cantidades, unidades = (300, 12, 450, 40), ("m2", "un", "m2", "m")
    cabeza = ("Ítem;" if con_item else "") + "Descripción;Unidad;Cantidad;P.U.;Total"
    filas = [f"{f'1.{i + 1};' if con_item else ''}{t};{u};{q};{p};{q * p}"
             for i, (t, u, q, p) in enumerate(zip(textos, unidades, cantidades, precios))]
    return "\n".join([cabeza, *filas]).encode()


@pytest.fixture
def cliente(uf: ValorUF) -> TestClient:
    servicio = crear_servicio_demo(uf=uf, repo=RepositorioMemoria())
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None,
                                    limite_subidas=LimitePorIP(maximo=100),
                                    limite_creaciones=LimitePorIP(maximo=100)), prefix=BASE)
    return TestClient(app)


def _crear(cliente: TestClient, itemizado: bytes = ITEMIZADO.encode()) -> dict:
    r = cliente.post(f"{BASE}/licitaciones", data={"nombre": "Plaza Los Aromos", "region": "13"},
                     files={"itemizado": ("itemizado.csv", itemizado, "text/csv")})
    assert r.status_code == 201, r.text
    return r.json()


def _subir(cliente: TestClient, lid: str, oferente: str, contenido: bytes) -> dict:
    r = cliente.post(f"{BASE}/licitaciones/{lid}/cotizaciones", data={"oferente": oferente},
                     files={"archivo": ("oferta.csv", contenido, "text/csv")})
    assert r.status_code == 200, r.text
    return r.json()


def test_itemizado_sin_catalogo_queda_comparable_con_codigos_locales(cliente: TestClient) -> None:
    creada = _crear(cliente)
    assert (creada["partidas"], creada["partidas_dudosas"]) == (4, 0)
    codigos = [p["codigo"] for p in creada["itemizado"]]
    sufijo = creada["id"].rsplit("-", 1)[-1].upper()
    assert codigos == [f"{PREFIJO_LOCAL}{sufijo}-{n:03d}" for n in range(1, 5)]
    assert creada["itemizado"][0]["partida"].startswith("Escarpe y despeje")


def test_itemizado_que_calza_con_el_catalogo_no_recibe_codigos_locales(
        cliente: TestClient) -> None:
    creada = _crear(cliente, ITEMIZADO_CATALOGO.read_bytes())
    assert creada["partidas_dudosas"] == 1  # su dudosa sigue esperando a una persona
    assert not [p for p in creada["itemizado"] if p["codigo"].startswith(PREFIJO_LOCAL)]


def test_ofertas_se_comparan_entre_oferentes_y_el_hallazgo_cita_la_evidencia(
        cliente: TestClient) -> None:
    lid = _crear(cliente)["id"]
    _subir(cliente, lid, "Constructora Uno", _oferta((1200, 150000, 4000, 9000)))
    _subir(cliente, lid, "Constructora Dos", _oferta((1300, 160000, 4200, 9500), con_item=False))
    _subir(cliente, lid, "Constructora Tres", _oferta((1250, 155000, 16000, 9200)))
    hallazgos = cliente.get(f"{BASE}/licitaciones/{lid}/hallazgos").json()
    assert not [h for h in hallazgos if h["tipo"] == "codigo_dudoso"]
    precio = [h for h in hallazgos if h["tipo"] == "precio_fuera_de_rango"]
    assert [(h["oferente"], h["partida_nombre"][:7]) for h in precio] == [
        ("Constructora Tres", "Pintura")]
    textos = [f["texto"] for f in precio[0]["fuentes"]]
    assert any("fila 4 del itemizado" in t and "número de ítem 1.3" in t for t in textos), textos


def test_sin_numero_de_item_empareja_por_descripcion_con_su_parecido(uf: ValorUF) -> None:
    itemizado = _itemizado_local(("Pintura esmalte al agua en muros", "m2"),
                                 ("Retiro de escombros a botadero", "m3"))
    cot = emparejar(_cotizacion(("PINTURA ESMALTE AL AGUA EN MUROS.", "m2")), itemizado)
    linea = cot.lineas[0]
    assert (linea.codigo, linea.metodo, linea.dudosa) == (itemizado[0].codigo,
                                                          Metodo.EMPAREJADA, False)
    assert linea.emparejada is not None
    assert (linea.emparejada.via, linea.emparejada.fila_itemizado) == ("descripcion", 2)
    assert linea.emparejada.parecido >= emparejar_local.PARECIDO_MINIMO


@pytest.mark.parametrize("texto, unidad", [
    ("Instalación de faenas y letrero de obra", "m2"),  # bajo el umbral
    ("Pintura esmalte al agua en muros", "m3"),  # otra unidad
])
def test_bajo_el_umbral_o_con_otra_unidad_la_linea_sigue_dudosa(texto: str, unidad: str) -> None:
    itemizado = _itemizado_local(("Pintura esmalte al agua en muros", "m2"))
    cot = emparejar(_cotizacion((texto, unidad)), itemizado)
    assert cot.lineas[0].dudosa and cot.lineas[0].emparejada is None


def test_otra_medida_no_se_empareja() -> None:
    itemizado = _itemizado_local(("Cañería de cobre tipo L 22 mm", "m"))
    cot = emparejar(_cotizacion(("Cañería de cobre tipo L 15 mm", "m")), itemizado)
    assert cot.lineas[0].dudosa


def test_descripciones_repetidas_se_reparten_por_orden() -> None:
    ventana = ("Ventana corredera de PVC", "un")
    itemizado = _itemizado_local(ventana, ventana)
    cot = emparejar(_cotizacion(ventana, ventana, ventana), itemizado)
    assert [l.codigo for l in cot.lineas] == [itemizado[0].codigo, itemizado[1].codigo, None]


def test_numero_de_item_empareja_aunque_la_descripcion_cambie() -> None:
    itemizado = _itemizado_local(("Provisión e instalación de escaño de madera", "un"),
                                 ("Provisión e instalación de basurero metálico", "un"),
                                 items=("2.1", "2.2"))
    cot = emparejar(_cotizacion(("Instalación de escaño madera", "un"), items=("2.1",)),
                    itemizado)
    assert cot.lineas[0].codigo == itemizado[0].codigo
    assert cot.lineas[0].emparejada is not None and cot.lineas[0].emparejada.via == "item"


def test_licitacion_sin_partidas_locales_no_cambia_la_cotizacion() -> None:
    cot = _cotizacion(("Pintura esmalte al agua en muros", "m2"))
    assert emparejar(cot, ()) is cot


# --- fábricas ----------------------------------------------------------------------------


def _cruda(texto: str, unidad: str, fila: int, item: str | None = None) -> LineaCruda:
    return LineaCruda(descripcion=texto, unidad=unidad, cantidad=10.0, pu=1000.0, total=10000.0,
                      tipo=TipoLinea.PARTIDA, origen=Origen(archivo="x.csv", fila=fila), item=item)


def _dudosa(cruda: LineaCruda) -> Linea:
    return Linea(cruda=cruda, codigo=None, unidad=cruda.unidad, confianza=0.0,
                 metodo=Metodo.SIN_CODIGO, dudosa=True)


def _itemizado_local(*filas: tuple[str, str], items: tuple[str, ...] = ()) -> tuple[Linea, ...]:
    lineas = tuple(_dudosa(_cruda(t, u, n + 2, items[n] if n < len(items) else None))
                   for n, (t, u) in enumerate(filas))
    return con_codigos_locales(lineas, "plaza-abc123")


def _cotizacion(*filas: tuple[str, str], items: tuple[str, ...] = ()) -> Cotizacion:
    lineas = tuple(_dudosa(_cruda(t, u, n + 2, items[n] if n < len(items) else None))
                   for n, (t, u) in enumerate(filas))
    recepcion = Recepcion(licitacion_id="plaza-abc123", oferente="Uno", rut="1-9", corto="Uno",
                          archivo="x.csv", hash="h", recibido_en="2026-12-19T10:00:00+00:00")
    return Cotizacion(recepcion=recepcion, lineas=lineas, total_declarado=None, neto_ofertado=0)


def test_itemizado_de_2000_partidas_se_crea_y_compara_sin_explotar(cliente: TestClient) -> None:
    """Tope de 2.500 partidas: crear y subir una oferta de 2.000 líneas no es cuadrático
    (medido: ~1,5 s crear y ~3 s subir; el tope del test es holgado para CI)."""
    import time
    filas = [f"{n // 50 + 1}.{n % 50 + 1};Partida singular {n} sector {n % 37} nivel {n // 100};"
             f"m2;{n % 90 + 1}" for n in range(2000)]
    itemizado = "\n".join(["Ítem;Descripción;Unidad;Cantidad", *filas]).encode()
    inicio = time.monotonic()
    creada = _crear(cliente, itemizado)
    oferta = "\n".join(["Ítem;Descripción;Unidad;Cantidad;P.U.;Total",
                        *(f"{f};1000;" for f in filas)]).encode()
    subida = _subir(cliente, creada["id"], "Constructora Uno", oferta)
    assert time.monotonic() - inicio < 30
    assert (creada["partidas"], creada["partidas_dudosas"]) == (2000, 0)
    assert subida["partidas_leidas"] == 2000
    assert not [h for h in subida["hallazgos_nuevos"] if h["tipo"] == "codigo_dudoso"]
