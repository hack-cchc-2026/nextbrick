"""POST /licitaciones/{id}/reiniciar-demo: la obra Coigües vuelve a un punto conocido con el
mismo id, y los correos que llegan después dan lo que dice su LEEME (sin modelo)."""

from __future__ import annotations

import base64
import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.ingesta_bandeja import BandejaMemoria
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.modelos import ValorUF
from nextbrick_estudio.repositorio import RepositorioMemoria

BASE = "/api/estudio"
SECRETO = "secreto-de-prueba"
COI = Path(__file__).resolve().parents[1] / "ejemplos" / "obra-coigues"
LID = "climatizacion-y-envolvente-termica-conjunto-los-2518f1"
CASO = json.loads((COI / "caso.json").read_text(encoding="utf-8"))
WEB = {o["oferente"] for o in CASO["ofertas"] if not o["por_correo"]}
CORREO = [o for o in CASO["ofertas"] if o["por_correo"]]
TIPOS = {".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
         ".csv": "text/csv", ".pdf": "application/pdf"}
GANADORES = {"precio": "Climatérmica Cautín SpA", "equilibrado": "Aislaciones Ñielol SpA",
             "cumplimiento": "Térmica Llaima Ltda.", "integral": "Aislaciones Ñielol SpA"}
CAUTIN, LLAIMA, NIELOL, IMPERIAL, TOLTEN = (
    "Climatérmica Cautín SpA", "Térmica Llaima Ltda.", "Aislaciones Ñielol SpA",
    "Ventanas y Climas del Imperial Ltda.", "Envolventes Toltén SpA")
HALLAZGOS_LEEME = sorted([  # los 12 del LEEME de la obra
    ("anticipo_alto", CAUTIN), ("cantidad_baja", TOLTEN), ("codigo_dudoso", IMPERIAL),
    ("exclusion", CAUTIN), ("ficha_proveedor", NIELOL), ("ficha_proveedor", CAUTIN),
    ("global_sin_desglose", IMPERIAL), ("iva_o_moneda", NIELOL), ("iva_o_moneda", LLAIMA),
    ("omision", CAUTIN), ("precio_fuera_de_rango", IMPERIAL), ("validez_corta", CAUTIN)])


def _archivo(nombre: str) -> dict:
    ruta = COI / nombre
    return {"archivo": (ruta.name, ruta.read_bytes(), TIPOS[ruta.suffix])}


@pytest.fixture
def cliente(uf: ValorUF, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """Backend en memoria con el catálogo y el histórico de la obra (como en producción)."""
    monkeypatch.setenv("INGESTA_SECRETO", SECRETO)
    servicio = crear_servicio_demo(uf=uf, repo=RepositorioMemoria())
    bandeja = BandejaMemoria()

    def lim() -> LimitePorIP:
        return LimitePorIP(maximo=1000)

    app = FastAPI()
    app.include_router(crear_router(
        lambda: servicio, redactor=lambda: None, interprete=lambda: None,
        limite_subidas=lim(), limite_creaciones=lim(), limite_historico=lim(),
        limite_catalogo=lim(), limite_invitados=lim(), limite_ingesta=lim(),
        bandeja_correo=lambda: bandeja), prefix=BASE)
    c = TestClient(app)
    assert c.post(f"{BASE}/catalogo/importar", files=_archivo("catalogo.csv")).status_code == 200
    for tipo in ("precios", "proveedores"):
        r = c.post(f"{BASE}/historico/{tipo}", params={"modo": "sumar"},
                   files=_archivo(f"historico-{tipo}.csv"))
        assert r.status_code == 200, r.text
    return c


def _reiniciar(c: TestClient, punto: str | None = None, lid: str = LID):
    params = {"punto": punto} if punto else None
    return c.post(f"{BASE}/licitaciones/{lid}/reiniciar-demo", params=params)


def _correo(of: dict, message_id: str, **cambios: str) -> dict:
    texto = (COI / of["correo"]).read_text(encoding="utf-8").replace("{{LICITACION_ID}}", LID)
    return {**json.loads(texto), "MessageID": message_id, **cambios}


def _enviar(c: TestClient, correo: dict) -> dict:
    r = c.post(f"{BASE}/ingesta/correo", json=correo, headers={"X-Ingesta-Secreto": SECRETO})
    assert r.status_code == 200, r.text
    return r.json()


def _enviar_los_dos(c: TestClient, ronda: str) -> None:
    for of in CORREO:
        d = _enviar(c, _correo(of, f"<demo-{ronda}-{of['clave']}@prueba.example>"))
        assert d["estado"] == "procesado" and d["oferente"] == of["oferente"], d


def _vista(c: TestClient) -> dict:
    lic = c.get(f"{BASE}/licitaciones/{LID}").json()
    hallazgos = c.get(f"{BASE}/licitaciones/{LID}/hallazgos").json()
    return {"cotizaciones": {x["oferente"]: x.get("origen") for x in lic["cotizaciones"]},
            "adjudicacion": lic.get("adjudicacion"),
            "hallazgos": sorted((h["id"], h["tipo"], h["oferente"], h["estado"])
                                for h in hallazgos)}


def _ganadores(c: TestClient) -> dict:
    return {p: c.get(f"{BASE}/licitaciones/{LID}/ranking",
                     params={"preset": p}).json()["oferentes"][0]["oferente"]
            for p in GANADORES}


def _desordenar(c: TestClient) -> None:
    """Lo que hace la gente en la demo: correos, decisiones, sinónimo aprendido, adjudicar."""
    _enviar_los_dos(c, "vieja")
    hallazgos = c.get(f"{BASE}/licitaciones/{LID}/hallazgos").json()
    for h in hallazgos:
        decision = "confirmar" if h["tipo"] == "codigo_dudoso" else "descartar"
        cuerpo = {"decision": decision}
        if h["tipo"] == "codigo_dudoso":
            cuerpo["codigo"] = "NB-CLI-TER-001"
        assert c.post(f"{BASE}/hallazgos/{h['id']}/decision", json=cuerpo).status_code == 200
    assert any(h.get("sinonimo_aprendido")
               for h in c.get(f"{BASE}/licitaciones/{LID}/hallazgos").json())
    r = c.post(f"{BASE}/licitaciones/{LID}/adjudicacion",
               json={"oferente": "Aislaciones Ñielol SpA"})
    assert r.status_code == 200, r.text


def test_disponibilidad_dice_los_puntos(cliente: TestClient) -> None:
    d = cliente.get(f"{BASE}/licitaciones/{LID}/reiniciar-demo").json()
    assert d["disponible"] and d["punto_por_omision"] == "antes_correo"
    assert [p["punto"] for p in d["puntos"]] == ["antes_correo", "cero", "sin_licitacion"]
    mirador = cliente.get(f"{BASE}/licitaciones/mirador-sanitarias/reiniciar-demo").json()
    assert mirador["disponible"] and mirador["tipo"] == "demo_incorporada"
    assert cliente.get(f"{BASE}/licitaciones/no-existe/reiniciar-demo").status_code == 404


def test_antes_correo_deja_las_tres_de_la_web(cliente: TestClient) -> None:
    r = _reiniciar(cliente)
    assert r.status_code == 200, r.text
    assert r.json()["punto"] == "antes_correo" and r.json()["id"] == LID
    v = _vista(cliente)
    assert v["cotizaciones"] == {o: "web" for o in WEB}
    assert v["adjudicacion"] is None
    assert v["hallazgos"] and all(estado == "pendiente" for *_, estado in v["hallazgos"])
    assert {of for _, _, of, _ in v["hallazgos"]} <= WEB
    assert cliente.get(f"{BASE}/licitaciones/{LID}/corridas").json()["total"] == 0


def test_cero_deja_la_licitacion_sin_cotizaciones(cliente: TestClient) -> None:
    assert _reiniciar(cliente, "cero").status_code == 200
    lic = cliente.get(f"{BASE}/licitaciones/{LID}").json()
    assert lic["cotizaciones"] == [] and lic.get("adjudicacion") is None
    assert cliente.get(f"{BASE}/licitaciones/{LID}/hallazgos").json() == []
    invitados = cliente.get(f"{BASE}/licitaciones/{LID}/invitados").json()
    assert len(invitados["invitados"]) == 5
    presupuesto = cliente.get(f"{BASE}/licitaciones/{LID}/presupuesto").json()
    assert presupuesto.get("cargado") or presupuesto.get("partidas")


def test_correos_despues_de_antes_correo_dan_lo_del_leeme(cliente: TestClient) -> None:
    assert _reiniciar(cliente).status_code == 200
    _enviar_los_dos(cliente, "1")
    v = _vista(cliente)
    assert v["cotizaciones"] == {**{o: "web" for o in WEB},
                                 **{o["oferente"]: "correo" for o in CORREO}}
    assert sorted((t, of) for _, t, of, _ in v["hallazgos"]) == HALLAZGOS_LEEME
    assert _ganadores(cliente) == GANADORES


def test_reiniciar_despues_de_una_demo_vuelve_igual_y_repetible(cliente: TestClient) -> None:
    assert _reiniciar(cliente).status_code == 200
    limpia = _vista(cliente)
    _desordenar(cliente)
    for _ in range(2):  # repetirlo deja lo mismo
        assert _reiniciar(cliente).status_code == 200
        assert _vista(cliente) == limpia
    # el correo de antes (mismo message_id) es duplicado; uno nuevo se procesa de nuevo
    viejo = _enviar(cliente, _correo(CORREO[0], "<demo-vieja-C@prueba.example>"))
    assert viejo.get("duplicado") is True
    assert _vista(cliente) == limpia
    _enviar_los_dos(cliente, "2")
    v = _vista(cliente)
    # la partida dudosa vuelve a salir (el sinónimo aprendido se olvidó)
    assert sorted((t, of) for _, t, of, _ in v["hallazgos"]) == HALLAZGOS_LEEME
    assert all(estado == "pendiente" for *_, estado in v["hallazgos"])
    assert _ganadores(cliente) == GANADORES


def test_correo_desde_cualquier_casilla_por_la_direccion(cliente: TestClient) -> None:
    """Lo que hará la persona en vivo: su propio correo, la dirección con +<id>, sin código."""
    assert _reiniciar(cliente).status_code == 200
    for of in CORREO:
        d = _enviar(cliente, _correo(
            of, f"<vivo-{of['clave']}@gmail.example>", From="demo.brickies@gmail.com",
            FromName="Persona de la demo", Subject="Cotización",
            To=f"bea451aa98e9d8257ebc+{LID}@cloudmailin.net",
            OriginalRecipient=f"bea451aa98e9d8257ebc+{LID}@cloudmailin.net"))
        assert d["estado"] == "procesado" and d["oferente"] == of["oferente"], d
    assert sorted((t, of) for _, t, of, _ in _vista(cliente)["hallazgos"]) == HALLAZGOS_LEEME
    assert _ganadores(cliente) == GANADORES


def _correo_nueva(message_id: str, archivo: Path = COI / "correo-demo" / "itemizado-coigues.xlsx"
                  ) -> dict:
    """Lo que manda la persona en vivo: `[NB:nueva]` con el itemizado de la demo adjunto."""
    return {"From": "demo.brickies@gmail.com", "FromName": "Persona de la demo",
            "To": "bea451aa98e9d8257ebc@cloudmailin.net",
            "OriginalRecipient": "bea451aa98e9d8257ebc@cloudmailin.net",
            "Subject": "[NB:nueva] Licitación Climatización y envolvente térmica · "
                       "Conjunto Los Coigües",
            "MessageID": message_id, "Date": "Sat, 19 Dec 2026 09:00:00 -0300",
            "TextBody": "Adjunto el itemizado.",
            "Attachments": [{"Name": archivo.name, "ContentType": TIPOS[archivo.suffix],
                             "Content": base64.b64encode(archivo.read_bytes()).decode()}]}


def test_sin_licitacion_y_crearla_por_correo_con_el_mismo_id(cliente: TestClient) -> None:
    assert _reiniciar(cliente, "cero").status_code == 200
    cero = cliente.get(f"{BASE}/licitaciones/{LID}").json()
    _desordenar(cliente)
    r = _reiniciar(cliente, "sin_licitacion")
    assert r.status_code == 200, r.text
    assert r.json()["despues"] == {"decisiones": 0, "adjudicacion": None,
                                   "cotizaciones_subidas": 0}
    assert cliente.get(f"{BASE}/licitaciones/{LID}").status_code == 404
    assert LID not in {l["id"] for l in cliente.get(f"{BASE}/licitaciones").json()}
    # el botón sigue disponible y se puede repetir aunque no exista
    d = cliente.get(f"{BASE}/licitaciones/{LID}/reiniciar-demo")
    assert d.status_code == 200 and d.json()["disponible"]
    assert _reiniciar(cliente, "sin_licitacion").status_code == 200
    # una cotización antes de crearla queda sin licitación
    antes = _enviar(cliente, _correo(CORREO[0], "<antes-de-crear@prueba.example>"))
    assert antes["estado"] == "sin_licitacion"
    # el correo [NB:nueva] la crea con el mismo id y los datos de `cero`
    creado = _enviar(cliente, _correo_nueva("<nueva-1@gmail.example>"))
    assert creado["estado"] == "procesado" and creado["licitacion_creada"], creado
    assert creado["licitacion_id"] == LID
    lic = cliente.get(f"{BASE}/licitaciones/{LID}").json()
    for campo in ("nombre", "obra", "region", "especialidad"):
        assert lic.get(campo) == cero.get(campo), campo
    assert lic["cotizaciones"] == []
    listado = {l["id"]: l for l in cliente.get(f"{BASE}/licitaciones").json()}
    assert listado[LID]["origen"] == "correo"
    assert len(cliente.get(f"{BASE}/licitaciones/{LID}/invitados").json()["invitados"]) == 5
    # reintento del proveedor (mismo message_id): duplicado, no otra licitación
    assert _enviar(cliente, _correo_nueva("<nueva-1@gmail.example>")).get("duplicado")
    # otro [NB:nueva] con la licitación viva no la pisa
    otra = _enviar(cliente, _correo_nueva("<nueva-2@gmail.example>"))
    assert otra["licitacion_id"] == LID
    # después llegan las cotizaciones con [NB:<id>]
    _enviar_los_dos(cliente, "tras-crear")
    v = _vista(cliente)
    assert v["cotizaciones"] == {o["oferente"]: "correo" for o in CORREO}
    # y se puede volver a cualquier punto
    assert _reiniciar(cliente).status_code == 200
    assert _vista(cliente)["cotizaciones"] == {o: "web" for o in WEB}


def test_itemizado_cualquiera_por_correo_crea_otra_licitacion(cliente: TestClient) -> None:
    """Solo el itemizado de la demo (nombre y códigos) cae en el id de la demo."""
    assert _reiniciar(cliente, "sin_licitacion").status_code == 200
    creado = _enviar(cliente, _correo_nueva("<nueva-csv@gmail.example>", COI / "itemizado.csv"))
    assert creado["estado"] == "procesado" and creado["licitacion_id"] != LID, creado
    assert cliente.get(f"{BASE}/licitaciones/{LID}").status_code == 404


def test_obra_real_no_se_reinicia(cliente: TestClient) -> None:
    itemizado = COI / "itemizado.csv"
    lic = cliente.post(f"{BASE}/licitaciones", data={
        "nombre": "Obra real", "obra": "Edificio real", "region": "13"},
        files={"itemizado": (itemizado.name, itemizado.read_bytes(), "text/csv")}).json()["id"]
    r = cliente.post(f"{BASE}/licitaciones/{lic}/cotizaciones",
                     data={"oferente": "Climatérmica Cautín SpA"},
                     files=_archivo("cot-a-climatermica-cautin.xlsx"))
    assert r.status_code == 200, r.text
    r = _reiniciar(cliente, lid=lic)
    assert r.status_code == 409 and "no es una obra de demo" in r.json()["detail"]
    assert len(cliente.get(f"{BASE}/licitaciones/{lic}").json()["cotizaciones"]) == 1
    assert _reiniciar(cliente, lid="no-existe").status_code == 404
    assert _reiniciar(cliente, punto="ayer").status_code == 422


def test_demo_incorporada_usa_su_reinicio(cliente: TestClient) -> None:
    lid = "mirador-sanitarias"
    h = cliente.get(f"{BASE}/licitaciones/{lid}/hallazgos").json()[0]
    cliente.post(f"{BASE}/hallazgos/{h['id']}/decision", json={"decision": "descartar"})
    r = _reiniciar(cliente, lid=lid)
    assert r.status_code == 200 and r.json()["tipo"] == "demo_incorporada"
    assert all(x["estado"] == "pendiente"
               for x in cliente.get(f"{BASE}/licitaciones/{lid}/hallazgos").json())
    eventos = cliente.get(f"{BASE}/licitaciones/{lid}/auditoria").json()
    assert any(e["accion"] == "reiniciar_demo" for e in eventos)


def test_respaldos_al_dia_con_la_obra(monkeypatch: pytest.MonkeyPatch) -> None:
    """Si cambian los archivos de la obra, hay que regenerar los respaldos (el script)."""
    monkeypatch.setenv("INGESTA_SECRETO", SECRETO)
    from scripts import generar_respaldos_coigues as gen

    for nombre, datos in gen.generar().items():
        guardado = json.loads((COI / "respaldos" / nombre).read_text(encoding="utf-8"))
        assert datos == guardado, (f"respaldos/{nombre} desactualizado: correr "
                                   "uv run python scripts/generar_respaldos_coigues.py")


# --- un correo con varios adjuntos: se separan por oferente --------------------------------

DEMO = COI / "correo-demo"
COTIZACIONES_DEMO = ("cot-a-climatermica-cautin.xlsx", "cot-b-termica-llaima.csv",
                     "cot-c-aislaciones-nielol-uf.xlsx", "cot-d-ventanas-imperial.xlsx",
                     "cot-e-envolventes-tolten.pdf")


def _adjuntos(*rutas: Path) -> list[dict]:
    return [{"Name": r.name, "ContentType": TIPOS[r.suffix],
             "Content": base64.b64encode(r.read_bytes()).decode()} for r in rutas]


def _correo_todo(message_id: str, cotizaciones: tuple[str, ...] = COTIZACIONES_DEMO) -> dict:
    """Camino B: `[NB:nueva]` + el itemizado + las cotizaciones, todo en un correo."""
    return {**_correo_nueva(message_id), "Attachments": _adjuntos(
        DEMO / "itemizado-coigues.xlsx", *(DEMO / n for n in cotizaciones))}


def test_un_correo_con_itemizado_y_las_cinco_cotizaciones(cliente: TestClient) -> None:
    assert _reiniciar(cliente, "sin_licitacion").status_code == 200
    d = _enviar(cliente, _correo_todo("<todo-1@gmail.example>"))
    assert d["estado"] == "procesado" and d["licitacion_creada"], d
    assert d["licitacion_id"] == LID and d["motivo"] is None, d
    resultados = {a["nombre"]: a["resultado"] for a in d["adjuntos"]}
    assert resultados["itemizado-coigues.xlsx"] == "Licitación creada"
    assert resultados["cot-e-envolventes-tolten.pdf"] == f"Cotización de {TOLTEN}"
    assert resultados["cot-b-termica-llaima.csv"] == f"Cotización de {LLAIMA}"
    v = _vista(cliente)
    assert v["cotizaciones"] == {o: "correo" for o in (CAUTIN, LLAIMA, NIELOL, IMPERIAL, TOLTEN)}
    # la bandeja pública dice en qué quedó cada adjunto
    publico = next(c for c in cliente.get(f"{BASE}/ingesta/bandeja").json()
                   if c["id"] == d["id"])
    assert {a["nombre"]: a["resultado"] for a in publico["adjuntos"]} == resultados
    # reenviar el mismo correo no duplica nada
    otra_vez = _enviar(cliente, _correo_todo("<todo-1@gmail.example>"))
    assert otra_vez.get("duplicado") is True
    assert _vista(cliente) == v
    assert len([l for l in cliente.get(f"{BASE}/licitaciones").json() if l["id"] == LID]) == 1


def test_correo_a_la_licitacion_con_tres_oferentes_los_separa(cliente: TestClient) -> None:
    assert _reiniciar(cliente, "cero").status_code == 200
    correo = {**_correo(CORREO[0], "<tres@gmail.example>"),
              "From": "porta.historia@gmail.com", "FromName": "Persona que porta",
              "Attachments": _adjuntos(*(DEMO / n for n in COTIZACIONES_DEMO[:3]))}
    d = _enviar(cliente, correo)
    assert d["estado"] == "procesado", d
    assert {a["oferente"] for a in d["adjuntos"]} == {CAUTIN, LLAIMA, NIELOL}
    assert set(_vista(cliente)["cotizaciones"]) == {CAUTIN, LLAIMA, NIELOL}


def test_dos_archivos_del_mismo_oferente_quedan_en_una_cotizacion(cliente: TestClient) -> None:
    assert _reiniciar(cliente, "cero").status_code == 200
    ruta = DEMO / "cot-c-aislaciones-nielol-uf.xlsx"
    copia = {"Name": "cot-c-parte-2.xlsx", "ContentType": TIPOS[".xlsx"],
             "Content": base64.b64encode(ruta.read_bytes()).decode()}
    correo = {**_correo(CORREO[0], "<partida@gmail.example>"),
              "Attachments": [*_adjuntos(ruta), copia]}
    d = _enviar(cliente, correo)
    assert d["estado"] == "procesado" and d["oferente"] == NIELOL, d
    assert all(a["estado"] == "cargado" for a in d["adjuntos"])
    assert len({a["version"] for a in d["adjuntos"]}) == 1  # una sola versión combinada
    assert _vista(cliente)["cotizaciones"] == {NIELOL: "correo"}
