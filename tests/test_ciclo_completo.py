"""El ciclo completo de Estudios y Subcontratos, por la API, como lo recorre un jefe de estudios.

Crear la licitación, cargar el presupuesto, recibir tres cotizaciones, decidir los hallazgos,
correr el agente, consultar a un oferente y aplicar su corrección, ponderar, adjudicar, sacar
el informe y el cuadro, pasar a CAD, cerrar el contrato, ver lo aprendido, respaldar y
restaurar, revisar la auditoría y borrar (o reiniciar, en la demo).

Todo en memoria (sin DATABASE_URL), sin red y sin modelo. Cada test usa su propia IP en
`X-Forwarded-For` para no chocar con los límites por minuto de otros tests.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.index import crear_app

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "estudio" / "ejemplos"
PRESETS = ("precio", "equilibrado", "cumplimiento")
DEMO = "mirador-sanitarias"
AUTOR = "Jefa de estudios"
LINEA_DUDOSA = "Tubería sanitaria tipo pesado"
RED_SECA = "Cañeria acero 100 red seca"  # en el ejemplo viene a $133.000: fuera de rango
PU_CORREGIDO = 52_500
ENTORNO_FUERA = ("DATABASE_URL", "POSTGRES_URL", "ANTHROPIC_API_KEY", "OPENAI_API_KEY",
                 "LLM_PROVIDER", "OPENAI_MODEL", "NEXTBRICK_CAD_HANDOFF_URL")
CACHES = ("servicio_por_defecto", "repositorio_por_defecto", "historico_por_defecto",
          "bandeja_por_defecto", "cierres_por_defecto", "redactor_por_defecto",
          "llm_por_defecto", "interprete_por_defecto")


# --- entorno -------------------------------------------------------------------------------


def _limpiar_singletons() -> None:
    from nextbrick_estudio import api as api_estudio

    for nombre in CACHES:
        getattr(api_estudio, nombre).cache_clear()


@pytest.fixture
def app(monkeypatch: pytest.MonkeyPatch) -> Iterator[object]:
    """La app real (estudio + CAD) con almacenes en memoria, UF de respaldo y sin red."""
    for nombre in ENTORNO_FUERA:
        monkeypatch.delenv(nombre, raising=False)

    def sin_red(*_: object, **__: object) -> None:
        raise OSError("Los tests no salen a la red")

    monkeypatch.setattr("urllib.request.urlopen", sin_red)
    aplicacion = crear_app()
    from nextbrick_estudio import api as api_estudio
    from nextbrick_estudio.pipeline import cargar_recursos
    from nextbrick_estudio.uf import uf_respaldo

    monkeypatch.setattr(api_estudio, "obtener_uf", lambda cfg: uf_respaldo(cfg))
    # Producción ya no procesa las demo ficticias; este ciclo recorre Mirador, así que la carga.
    monkeypatch.setattr(api_estudio, "LICITACIONES_PRODUCCION", api_estudio.LICITACIONES_DEMO)
    assert cargar_recursos().config.uf  # la config se lee antes de limpiar
    _limpiar_singletons()
    yield aplicacion
    _limpiar_singletons()


def _cliente(app: object, ip: str) -> TestClient:
    return TestClient(app, headers={"X-Forwarded-For": ip, "X-Autor": AUTOR})


# --- datos de prueba -----------------------------------------------------------------------


def _num(texto: str) -> float:
    return float(texto.replace(".", "").replace(",", "."))


def _cotizacion(oferente: str, factor: float, fijos: dict[str, int] | None = None,
                extra: tuple[str, str, str, str] | None = None) -> bytes:
    """CSV derivado de `cotizacion-ejemplo.csv`: P.U. × factor (salvo `fijos`) y total cuadrado."""
    lineas = (EJEMPLOS / "cotizacion-ejemplo.csv").read_text(encoding="utf-8").splitlines()
    filas = [tuple(l.split(";")[:4]) for l in lineas[2:-1]] + ([extra] if extra else [])
    salida, total = [f"{oferente};Cotización de prueba;;;", lineas[1]], 0
    for descripcion, unidad, cantidad, pu in filas:
        nuevo = (fijos or {}).get(descripcion, round(_num(pu) * factor))
        linea_total = round(_num(cantidad) * nuevo)
        total += linea_total
        salida.append(f"{descripcion};{unidad};{cantidad};{nuevo};{linea_total}")
    salida.append(f"TOTAL NETO;;;;{total}")
    return "\n".join(salida).encode("utf-8")


OFERENTES = {
    # el ejemplo tal cual: la red seca a $133.000 sale fuera de rango
    "Montajes Quebrada Verde": _cotizacion("Montajes Quebrada Verde", 1.0),
    # más barato, con una línea sin código (dudosa)
    "Hidro Sur": _cotizacion("Hidro Sur", 0.93, {RED_SECA: 52_000},
                             (LINEA_DUDOSA, "mts", "300", "9000")),
    "Aguas Claras": _cotizacion("Aguas Claras", 1.07, {RED_SECA: 55_000}),
}


# --- pasos del ciclo -----------------------------------------------------------------------


def _ok(r, codigo: int = 200):
    assert r.status_code == codigo, f"{r.request.method} {r.request.url}: {r.status_code} {r.text}"
    return r.json() if "json" in r.headers.get("content-type", "") else r


def _ranking(c: TestClient, base: str, preset: str = "precio") -> list[tuple[str, int]]:
    datos = _ok(c.get(f"{base}/ranking", params={"preset": preset}))
    return [(o["oferente"], o["puntaje"]) for o in datos["oferentes"]]


def _cargar_presupuesto(c: TestClient, base: str, itemizado: list[dict]) -> None:
    pus = [{"codigo": l["codigo"], "pu_estimado_clp": 15_000} for l in itemizado if l["codigo"]]
    datos = _ok(c.put(f"{base}/presupuesto", json=pus))
    assert datos["origen"] == "cargado" and datos["total"] > 0


FALTANTE = "Instalaciones que no cotizó"
RUT_INVITADO = "79.555.555-5"  # Aguas Claras: la subida web no trae RUT, se toma del invitado


def _invitar_y_fijar_plazo(c: TestClient, base: str) -> str:
    """Fecha de cierre futura e invitados: los tres que cotizarán y uno que no."""
    detalle = _ok(c.patch(base, json={"fecha_cierre": "2027-01-15"}))
    assert detalle["estado"] == "abierta" and detalle["dias_para_cierre"] > 0
    nombres = [*OFERENTES, FALTANTE]
    _ok(c.post(f"{base}/invitados", json=[
        {"nombre": n, **({"rut": RUT_INVITADO} if n == "Aguas Claras" else {})}
        for n in nombres]), 201)
    invitados = _ok(c.get(f"{base}/invitados"))
    faltante = next(i for i in invitados["invitados"] if i["nombre"] == FALTANTE)
    recordatorio = _ok(c.post(f"{base}/invitados/{faltante['id']}/recordatorio", json={}))
    assert recordatorio["generado_por"] == "plantilla"
    return faltante["id"]


def _ver_quien_cotizo(c: TestClient, base: str, faltante_id: str) -> None:
    invitados = _ok(c.get(f"{base}/invitados"))
    estados = {i["nombre"]: i["estado"] for i in invitados["invitados"]}
    assert all(estados[o] == "cotizó" for o in OFERENTES), estados
    assert estados[FALTANTE] == "invitado"
    declino = _ok(c.post(f"{base}/invitados/{faltante_id}/declino", json={"motivo": "Sin cupo"}))
    assert declino["estado"] == "declinó"


def _subir_cotizaciones(c: TestClient, base: str) -> None:
    for oferente, contenido in OFERENTES.items():
        datos = _ok(c.post(f"{base}/cotizaciones", data={"oferente": oferente},
                           files={"archivo": (f"{oferente}.csv", contenido, "text/csv")}))
        assert datos["oferente"] == oferente and datos["avisos_lectura"] == []
        assert datos["corrida_agente"]["modo"] == "guion"  # sin modelo
    ruts = {x["oferente"]: x["rut"] for x in _ok(c.get(base))["cotizaciones"]}
    assert ruts["Aguas Claras"] == RUT_INVITADO and ruts["Hidro Sur"] == "sin RUT"


def _decidir_hallazgos(c: TestClient, base: str) -> tuple[dict, dict]:
    """Confirma la dudosa (con su código sugerido) y el precio fuera de rango; descarta el resto."""
    hallazgos = _ok(c.get(f"{base}/hallazgos"))
    dudosa = next(h for h in hallazgos if h["tipo"] == "codigo_dudoso"
                  and h["oferente"] == "Hidro Sur")
    precio = next(h for h in hallazgos if h["tipo"] == "precio_fuera_de_rango"
                  and h["oferente"] == "Montajes Quebrada Verde")
    assert dudosa["texto_original"] == LINEA_DUDOSA and dudosa["codigo"]
    assert precio["valor"] == 133_000
    for h in hallazgos:
        decision = "confirmar" if h["id"] in (dudosa["id"], precio["id"]) else "descartar"
        datos = _ok(c.post(f"/api/estudio/hallazgos/{h['id']}/decision",
                           json={"decision": decision}))
        assert datos["estado"] in ("confirmada", "descartada")
    confirmada = _ok(c.post(f"/api/estudio/hallazgos/{dudosa['id']}/decision",
                            json={"decision": "confirmar"}))
    assert confirmada["sinonimo_aprendido"]["codigo"] == dudosa["codigo"]
    return dudosa, precio


def _correr_agente(c: TestClient, base: str, dudosa: dict) -> None:
    corrida = _ok(c.post(f"{base}/agente", params={"nueva": True}))
    herramientas = [p["herramienta"] for p in corrida["pasos"]]
    assert herramientas[0] == "listar_cotizaciones" and herramientas[-1] == "terminar"
    assert "presupuesto" in herramientas  # el agente mira el presupuesto cargado
    # ya decidida por la persona: el agente no vuelve a preguntar por ella
    assert dudosa["id"] not in {p["hallazgo_id"] for p in corrida["preguntas"]}
    assert _ok(c.get(f"{base}/agente"))["corrida_id"] == corrida["corrida_id"]


def _consultar_y_corregir(c: TestClient, base: str, precio: dict) -> None:
    antes = _ranking(c, base)
    url = f"{base}/hallazgos/{precio['id']}/consulta"
    borrador = _ok(c.post(url))
    assert borrador["oferente"] == "Montajes Quebrada Verde" and borrador["cuerpo"]
    assert _ok(c.post(f"{url}/enviada", json={}))["estado"] == "enviada"
    datos = _ok(c.post(f"{url}/respuesta", json={
        "texto": "Error de digitación: el P.U. correcto es $52.500.",
        "precio_corregido": PU_CORREGIDO}))
    assert datos["consulta"]["estado"] == "respondida"
    despues = _ranking(c, base)
    assert despues != antes, "la corrección del oferente no movió el ranking"
    puntaje = dict(despues)["Montajes Quebrada Verde"]
    assert puntaje > dict(antes)["Montajes Quebrada Verde"]
    vigentes = {h["id"] for h in _ok(c.get(f"{base}/hallazgos"))}
    assert precio["id"] not in vigentes  # con el precio corregido ya no está fuera de rango
    consultas = _ok(c.get(f"{base}/consultas"))
    assert [x["estado"] for x in consultas if x["hallazgo_id"] == precio["id"]] == ["respondida"]


def _ranking_tres_criterios(c: TestClient, base: str) -> str:
    primeros = {}
    for preset in PRESETS:
        filas = _ranking(c, base, preset)
        assert {o for o, _ in filas} >= set(OFERENTES)
        assert [p for _, p in filas] == sorted((p for _, p in filas), reverse=True)
        primeros[preset] = filas[0][0]
    assert c.get(f"{base}/ranking", params={"preset": "inventado"}).status_code == 422
    return primeros["equilibrado"]


def _adjudicar_y_exportar(c: TestClient, base: str, lid: str, ganador: str) -> None:
    # el nombre como lo escribe la persona: sin mayúsculas ni tildes
    datos = _ok(c.post(f"{base}/adjudicacion", json={"oferente": ganador.lower()}))
    assert datos["oferente"] == ganador
    otra = c.post(f"{base}/cotizaciones", data={"oferente": ganador},
                  files={"archivo": ("tarde.csv", OFERENTES["Hidro Sur"], "text/csv")})
    assert otra.status_code == 409  # adjudicada: su cotización ya no se reemplaza
    detalle = _ok(c.get(base))
    assert detalle["adjudicacion"]["oferente"] == ganador and detalle["estado"] == "adjudicada"
    pdf = _ok(c.get(f"{base}/informe.pdf"))
    assert pdf.content.startswith(b"%PDF") and len(pdf.content) > 1000
    xlsx = _ok(c.get(f"{base}/cuadro.xlsx"))
    assert xlsx.content.startswith(b"PK")  # zip de Office
    cad = _ok(c.get(f"{base}/contexto-cad"))
    assert cad["licitacion"]["id"] == lid and cad["adjudicacion"]["oferente"] == ganador
    inicio = _ok(c.get("/api/cad/inicio", params={"licitacion": lid}))
    assert inicio["licitacion"]["adjudicada"] is True
    assert inicio["licitacion"]["adjudicatario"] == ganador


def _cerrar_y_ver_lo_aprendido(c: TestClient, base: str, ganador: str) -> None:
    vigentes_antes = _ok(c.get("/api/estudio/historico"))["precios"]["vigentes"]
    cierre = _ok(c.post(f"{base}/cierre", json={
        "monto_final_clp": 175_000_000, "fecha_termino": "2026-12-01", "atraso_dias": 12,
        "ppc": 80, "nota": "Cierre de prueba"}))
    assert cierre["ficha_despues"]["oferente"] == ganador
    assert cierre["ficha_despues"]["sin_historia"] is False
    assert cierre["precios_agregados"]
    assert _ok(c.get(f"{base}/cierre"))["cierre"]["oferente"] == ganador
    historico = _ok(c.get("/api/estudio/historico"))
    assert historico["precios"]["vigentes"] > vigentes_antes
    assert ganador in {x["oferente"] for x in historico["cierres"]["lista"]}
    ranking = _ok(c.get(f"{base}/ranking"))["oferentes"]
    historial = {o["oferente"]: o["sin_historia"] for o in ranking}
    assert historial[ganador] is False
    # el cierre de uno no se le pega a los otros oferentes (sin RUT en la web)
    otros = [o for o in OFERENTES if o != ganador]
    assert all(historial[o] is True for o in otros), historial
    aprendidos = _ok(c.get("/api/estudio/sinonimos"))["aprendidos"]
    assert LINEA_DUDOSA in {s["texto_original"] for s in aprendidos}


def _acciones(c: TestClient, base: str) -> list[str]:
    return [e["accion"] for e in _ok(c.get(f"{base}/auditoria"))]


ACCIONES_DEL_CICLO = {"cambiar_ciclo_licitacion", "invitar_oferente", "registrar_recordatorio",
                      "declinar_invitacion", "cargar_presupuesto", "subir_cotizacion", "correr_agente",
                      "decidir_hallazgo", "enviar_consulta", "registrar_respuesta",
                      "adjudicar", "cerrar_contrato"}


# --- tests ---------------------------------------------------------------------------------


def test_ciclo_completo_de_una_licitacion_creada(app: object) -> None:
    c = _cliente(app, "10.77.0.1")
    itemizado = (EJEMPLOS / "itemizado-ejemplo.csv").read_bytes()
    creada = _ok(c.post("/api/estudio/licitaciones", data={
        "nombre": "Ciclo completo", "obra": "Obra de prueba", "region": "05",
        "especialidad": "sanitarias", "criterio_mandante": "equilibrado"},
        files={"itemizado": ("itemizado.csv", itemizado, "text/csv")}), 201)
    lid = creada["id"]
    base = f"/api/estudio/licitaciones/{lid}"
    assert creada["partidas"] == 13

    _cargar_presupuesto(c, base, creada["itemizado"])
    faltante = _invitar_y_fijar_plazo(c, base)
    _subir_cotizaciones(c, base)
    _ver_quien_cotizo(c, base, faltante)
    assert _ok(c.get(base))["n_cotizaciones"] == 3
    dudosa, precio = _decidir_hallazgos(c, base)
    _correr_agente(c, base, dudosa)
    _consultar_y_corregir(c, base, precio)
    ganador = _ranking_tres_criterios(c, base)
    _adjudicar_y_exportar(c, base, lid, ganador)
    _cerrar_y_ver_lo_aprendido(c, base, ganador)

    ranking = _ranking(c, base, "equilibrado")
    respaldo = _ok(c.get(f"{base}/respaldo"))
    restaurada = _ok(c.post("/api/estudio/licitaciones/respaldo", json=respaldo), 201)
    copia = f"/api/estudio/licitaciones/{restaurada['id']}"
    assert restaurada["id"] != lid
    assert _ranking(c, copia, "equilibrado") == ranking
    assert _ok(c.get(copia))["adjudicacion"]["oferente"] == ganador

    acciones = _acciones(c, base)
    assert acciones[0] == "crear_licitacion"
    assert ACCIONES_DEL_CICLO <= set(acciones), ACCIONES_DEL_CICLO - set(acciones)
    assert {e["autor"] for e in _ok(c.get(f"{base}/auditoria"))} == {AUTOR}

    for objetivo in (base, copia):
        _ok(c.delete(objetivo))
        assert c.get(objetivo).status_code == 404
    borradas = [e for e in _ok(c.get("/api/estudio/auditoria"))
                if e["accion"] == "borrar_licitacion"]
    assert {e["licitacion_id"] for e in borradas} >= {lid, restaurada["id"]}


def test_ciclo_completo_sobre_la_demo(app: object) -> None:
    c = _cliente(app, "10.77.0.2")
    base = f"/api/estudio/licitaciones/{DEMO}"
    demo = _ok(c.get(base))
    oferentes_demo = demo["n_cotizaciones"]
    itemizado = [{"codigo": p["codigo"]}
                 for p in _ok(c.get(f"{base}/presupuesto"))["partidas"]]

    _cargar_presupuesto(c, base, itemizado)
    faltante = _invitar_y_fijar_plazo(c, base)
    _subir_cotizaciones(c, base)
    _ver_quien_cotizo(c, base, faltante)
    assert _ok(c.get(base))["n_cotizaciones"] == oferentes_demo + 3
    dudosa, precio = _decidir_hallazgos(c, base)
    _correr_agente(c, base, dudosa)
    _consultar_y_corregir(c, base, precio)
    ganador = _ranking_tres_criterios(c, base)
    _adjudicar_y_exportar(c, base, DEMO, ganador)
    _cerrar_y_ver_lo_aprendido(c, base, ganador)

    ranking = _ranking(c, base, "equilibrado")
    respaldo = _ok(c.get(f"{base}/respaldo"))
    assert c.post("/api/estudio/licitaciones/respaldo", json=respaldo).status_code == 409
    restaurada = _ok(c.post("/api/estudio/licitaciones/respaldo", params={"sobre_demo": True},
                            json=respaldo), 201)
    assert restaurada["id"] == DEMO
    assert _ranking(c, base, "equilibrado") == ranking

    acciones = _acciones(c, base)
    assert ACCIONES_DEL_CICLO <= set(acciones), ACCIONES_DEL_CICLO - set(acciones)
    assert c.delete(base).status_code == 403  # la demo no se borra: se reinicia

    _ok(c.post(f"{base}/reiniciar", json={}))
    vuelta = _ok(c.get(base))
    assert vuelta["n_cotizaciones"] == oferentes_demo and vuelta["adjudicacion"] is None
    assert _ok(c.get(f"{base}/presupuesto"))["origen"] != "cargado"
    assert c.get(f"{base}/cierre").status_code == 404  # el cierre se va con el reinicio
    assert DEMO not in {x["licitacion_id"]
                        for x in _ok(c.get("/api/estudio/historico"))["cierres"]["lista"]}
    pendientes = {h["estado"] for h in _ok(c.get(f"{base}/hallazgos"))}
    assert pendientes == {"pendiente"}
