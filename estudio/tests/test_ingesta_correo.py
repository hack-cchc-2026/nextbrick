"""Ingesta de cotizaciones por correo: webhook, ruteo, bandeja y asignación manual."""

from __future__ import annotations

import base64
from pathlib import Path

import pytest
from conftest import LICITACION
from fastapi import FastAPI
from fastapi.testclient import TestClient

from nextbrick_estudio.api import crear_router, crear_servicio_demo
from nextbrick_estudio.ingesta_bandeja import BandejaMemoria
from nextbrick_estudio.ingesta_correo import oferente_de
from nextbrick_estudio.limite import LimitePorIP
from nextbrick_estudio.modelos import ValorUF

BASE = "/api/estudio"
WEBHOOK = f"{BASE}/ingesta/correo"
BANDEJA = f"{BASE}/ingesta/bandeja"
EJEMPLO = Path(__file__).resolve().parents[1] / "ejemplos" / "cotizacion-ejemplo.csv"
SECRETO = "secreto-de-prueba-no-real"
OFERENTE = "Montajes Quebrada Verde"
CABECERA = {"X-Ingesta-Secreto": SECRETO}


@pytest.fixture
def cliente(uf: ValorUF, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("INGESTA_SECRETO", SECRETO)
    servicio = crear_servicio_demo(uf=uf)
    bandeja = BandejaMemoria()
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None, bandeja_correo=lambda: bandeja,
                                    limite_ingesta=LimitePorIP(maximo=100)), prefix=BASE)
    return TestClient(app)


def _correo(asunto: str = f"Cotización [NB:{LICITACION}]", adjuntos: list | None = None,
            de: str = f"{OFERENTE} <ventas@quebradaverde.cl>", **extra: object) -> dict:
    if adjuntos is None:
        adjuntos = [{"nombre": "cotizacion.csv", "tipo": "text/csv",
                     "contenido_base64": base64.b64encode(EJEMPLO.read_bytes()).decode()}]
    return {"de": de, "asunto": asunto, "texto": "Adjunto cotización. Saludos.",
            "fecha": "2026-12-19T10:00:00-03:00", "adjuntos": adjuntos, **extra}


def _n_cotizaciones(cliente: TestClient) -> int:
    return cliente.get(f"{BASE}/licitaciones/{LICITACION}").json()["n_cotizaciones"]


def test_sin_variable_de_entorno_responde_503(cliente: TestClient,
                                               monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("INGESTA_SECRETO")
    r = cliente.post(WEBHOOK, json=_correo(), headers=CABECERA)
    assert r.status_code == 503 and "no configurada" in r.json()["detail"].lower()
    assert _n_cotizaciones(cliente) == 5


def test_secreto_malo_o_ausente_responde_401(cliente: TestClient) -> None:
    assert cliente.post(WEBHOOK, json=_correo(),
                        headers={"X-Ingesta-Secreto": "otro"}).status_code == 401
    assert cliente.post(WEBHOOK, json=_correo()).status_code == 401
    assert cliente.get(BANDEJA).json() == []


def test_secreto_por_basic_auth_tambien_sirve(cliente: TestClient) -> None:
    r = cliente.post(WEBHOOK, json=_correo(), auth=("ingesta", SECRETO))
    assert r.status_code == 200 and r.json()["estado"] == "procesado"


def test_correo_con_codigo_carga_la_cotizacion_y_genera_hallazgos(cliente: TestClient) -> None:
    r = cliente.post(WEBHOOK, json=_correo(), headers=CABECERA)
    assert r.status_code == 200, r.text
    correo = r.json()
    assert correo["estado"] == "procesado" and correo["licitacion_id"] == LICITACION
    assert correo["oferente"] == OFERENTE and correo["corrida_agente_id"]
    [adjunto] = correo["adjuntos"]
    assert adjunto["estado"] == "cargado" and adjunto["partidas_leidas"] == 15
    assert adjunto["hallazgos_nuevos"] > 0
    assert _n_cotizaciones(cliente) == 6
    hallazgos = cliente.get(f"{BASE}/licitaciones/{LICITACION}/hallazgos").json()
    assert any(h["oferente"] == OFERENTE for h in hallazgos)
    [en_bandeja] = cliente.get(BANDEJA).json()
    assert en_bandeja["id"] == correo["id"] and "texto" not in en_bandeja
    eventos = cliente.get(f"{BASE}/licitaciones/{LICITACION}/auditoria").json()
    assert any(e["accion"] == "ingesta_correo" and e["objetivo"] == correo["id"]
               and e["despues"]["estado"] == "procesado" for e in eventos)


def test_la_direccion_cotizaciones_mas_id_tambien_rutea(cliente: TestClient) -> None:
    r = cliente.post(WEBHOOK, headers=CABECERA, json=_correo(
        asunto="Cotización alcantarillado", para=f"cotizaciones+{LICITACION}@nextbrick.cl"))
    assert r.json()["estado"] == "procesado" and r.json()["licitacion_id"] == LICITACION


def test_sin_codigo_queda_sin_licitacion_y_asignar_lo_procesa(cliente: TestClient) -> None:
    r = cliente.post(WEBHOOK, json=_correo(asunto="Cotización alcantarillado"), headers=CABECERA)
    correo = r.json()
    assert r.status_code == 200 and correo["estado"] == "sin_licitacion"
    assert "código" in correo["motivo"] and _n_cotizaciones(cliente) == 5
    assert "NB:" not in correo["motivo"] and "<id>" not in correo["motivo"]

    asignado = cliente.post(f"{BANDEJA}/{correo['id']}/asignar",
                            json={"licitacion_id": LICITACION, "oferente": OFERENTE})
    assert asignado.status_code == 200, asignado.text
    assert asignado.json()["estado"] == "procesado"
    assert asignado.json()["adjuntos"][0]["estado"] == "cargado"
    assert _n_cotizaciones(cliente) == 6
    assert cliente.get(BANDEJA).json()[0]["estado"] == "procesado"
    # ya procesado: no se puede asignar de nuevo
    otra = cliente.post(f"{BANDEJA}/{correo['id']}/asignar",
                        json={"licitacion_id": LICITACION, "oferente": OFERENTE})
    assert otra.status_code == 409


def test_codigo_de_licitacion_inexistente_queda_sin_licitacion(cliente: TestClient) -> None:
    r = cliente.post(WEBHOOK, json=_correo(asunto="[NB:no-existe] cotización"), headers=CABECERA)
    assert r.json()["estado"] == "sin_licitacion" and "no-existe" in r.json()["motivo"]


def test_asignar_a_licitacion_inexistente_da_404(cliente: TestClient) -> None:
    correo = cliente.post(WEBHOOK, json=_correo(asunto="hola"), headers=CABECERA).json()
    r = cliente.post(f"{BANDEJA}/{correo['id']}/asignar",
                     json={"licitacion_id": "otra", "oferente": OFERENTE})
    assert r.status_code == 404
    assert cliente.post(f"{BANDEJA}/nada/asignar",
                        json={"licitacion_id": LICITACION, "oferente": OFERENTE}
                        ).status_code == 404


def test_sin_adjunto_queda_sin_adjunto(cliente: TestClient) -> None:
    r = cliente.post(WEBHOOK, json=_correo(adjuntos=[]), headers=CABECERA)
    assert r.json()["estado"] == "sin_adjunto"
    firma = [{"nombre": "logo.png", "tipo": "image/png", "contenido_base64": "iVBORw0K"}]
    r = cliente.post(WEBHOOK, json=_correo(adjuntos=firma), headers=CABECERA)
    assert r.json()["estado"] == "sin_adjunto"
    assert r.json()["adjuntos"][0]["estado"] == "omitido"
    assert _n_cotizaciones(cliente) == 5


def test_adjunto_ilegible_queda_en_error_con_motivo(cliente: TestClient) -> None:
    malo = [{"nombre": "c.csv", "tipo": "text/csv",
             "contenido_base64": base64.b64encode(b"hola;mundo\n1;2\n").decode()}]
    r = cliente.post(WEBHOOK, json=_correo(adjuntos=malo), headers=CABECERA)
    assert r.json()["estado"] == "error"
    assert "No se encontró una tabla de precios" in r.json()["motivo"]


def test_reintento_del_proveedor_con_mismo_id_no_duplica(cliente: TestClient) -> None:
    primero = cliente.post(WEBHOOK, json=_correo(id_mensaje="<abc@x>"), headers=CABECERA).json()
    segundo = cliente.post(WEBHOOK, json=_correo(id_mensaje="<abc@x>"), headers=CABECERA).json()
    assert segundo["id"] == primero["id"] and segundo["duplicado"] is True
    assert len(cliente.get(BANDEJA).json()) == 1


def test_formato_postmark(cliente: TestClient) -> None:
    postmark = {"From": "ventas@quebradaverde.cl", "FromName": OFERENTE,
                "To": "cotizaciones@nextbrick.cl", "Subject": f"[NB:{LICITACION}] cotización",
                "TextBody": "adjunto", "MessageID": "pm-1",
                "Attachments": [{"Name": "cot.csv", "ContentType": "text/csv",
                                 "Content": base64.b64encode(EJEMPLO.read_bytes()).decode()}]}
    r = cliente.post(WEBHOOK, json=postmark, headers=CABECERA)
    assert r.status_code == 200 and r.json()["estado"] == "procesado"
    assert r.json()["oferente"] == OFERENTE


def test_formato_invalido_da_422(cliente: TestClient) -> None:
    assert cliente.post(WEBHOOK, json={"asunto": "sin remitente"},
                        headers=CABECERA).status_code == 422


def test_post_cotizaciones_sigue_igual(cliente: TestClient) -> None:
    r = cliente.post(f"{BASE}/licitaciones/{LICITACION}/cotizaciones",
                     data={"oferente": OFERENTE},
                     files={"archivo": ("c.csv", EJEMPLO.read_bytes(), "text/csv")})
    assert r.status_code == 200
    assert set(r.json()) == {"oferente", "partidas_leidas", "reemplazada", "avisos_lectura",
                             "hallazgos_nuevos", "corrida_agente",
                             "version", "version_anterior", "ronda",
                           "rut_valido", "aviso_rut"}  # claves nuevas (versiones)
    assert r.json()["corrida_agente"]["corrida_id"]


def test_oferente_sale_del_remitente_o_del_dominio() -> None:
    conocidos = ["Hidro Norte", "Montajes Quebrada Verde"]
    assert oferente_de("Juan Pérez <jperez@hidronorte.cl>", conocidos) == "Hidro Norte"
    assert oferente_de("MONTAJES QUEBRADA VERDE <a@gmail.com>", conocidos) == \
        "Montajes Quebrada Verde"
    assert oferente_de("Constructora Sur <c@consur.cl>", conocidos) == "Constructora Sur"
    assert oferente_de("ventas@aguas-claras.cl", conocidos) == "Aguas Claras"
    assert oferente_de("x@gmail.com", conocidos) == ""


# --- licitación cerrada o adjudicada (misma regla que la subida web) ----------------------

def test_correo_a_licitacion_cerrada_queda_en_bandeja_y_no_se_carga(cliente: TestClient) -> None:
    lic = f"{BASE}/licitaciones/{LICITACION}"
    assert cliente.patch(lic, json={"estado": "cerrada"}).json()["estado"] == "cerrada"
    r = cliente.post(WEBHOOK, json=_correo(), headers=CABECERA)
    assert r.status_code == 200, r.text
    correo = r.json()
    assert correo["estado"] == "error" and correo["licitacion_id"] == LICITACION
    assert correo["motivo"].startswith("Licitación cerrada") and "cerrada" in correo["motivo"]
    assert [a["estado"] for a in correo["adjuntos"]] == ["pendiente"]
    assert _n_cotizaciones(cliente) == 5
    [en_bandeja] = cliente.get(BANDEJA).json()
    assert en_bandeja["id"] == correo["id"] and en_bandeja["estado"] == "error"

    asignar = f"{BANDEJA}/{correo['id']}/asignar"
    cuerpo = {"licitacion_id": LICITACION, "oferente": OFERENTE}
    r = cliente.post(asignar, json=cuerpo)
    assert r.status_code == 409 and "cerrada" in r.json()["detail"]
    assert _n_cotizaciones(cliente) == 5

    cliente.patch(lic, json={"estado": "abierta"})
    r = cliente.post(asignar, json=cuerpo)
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "procesado" and _n_cotizaciones(cliente) == 6


def test_correo_a_licitacion_adjudicada_no_se_carga(cliente: TestClient) -> None:
    lic = f"{BASE}/licitaciones/{LICITACION}"
    oferente = cliente.get(f"{lic}/ranking").json()["oferentes"][0]["oferente"]
    cliente.post(f"{lic}/adjudicacion", json={"oferente": oferente})
    correo = cliente.post(WEBHOOK, json=_correo(), headers=CABECERA).json()
    assert correo["estado"] == "error" and "adjudicada" in correo["motivo"]
    assert _n_cotizaciones(cliente) == 5


def test_bandeja_no_expone_el_correo_completo_ni_el_contenido(cliente: TestClient) -> None:
    largo = "Cotización alcantarillado torre norte " + "x" * 200
    sin = cliente.post(WEBHOOK, headers=CABECERA, json=_correo(asunto=largo)).json()
    assert sin["estado"] == "sin_licitacion"
    cliente.post(WEBHOOK, headers=CABECERA, json=_correo())
    bandeja = cliente.get(BANDEJA)
    assert bandeja.status_code == 200
    texto = bandeja.text
    assert "ventas@quebradaverde.cl" not in texto
    assert "Adjunto cotización" not in texto  # cuerpo
    contenido = base64.b64encode(EJEMPLO.read_bytes()).decode()
    assert contenido[:40] not in texto
    for correo in bandeja.json():
        assert correo["remitente"] == "v***@quebradaverde.cl"
        assert len(correo["asunto"]) <= 80
        assert {"id", "estado", "motivo", "licitacion_id", "oferente", "adjuntos",
                "recibido_en"} <= set(correo)
        assert all(set(a) == {"nombre", "tipo", "estado", "resultado"} for a in correo["adjuntos"])
    procesado = next(c for c in bandeja.json() if c["estado"] == "procesado")
    assert procesado["oferente"] == OFERENTE
    # asignar sigue funcionando por id del correo y tampoco devuelve el correo completo
    asignado = cliente.post(f"{BANDEJA}/{sin['id']}/asignar",
                            json={"licitacion_id": LICITACION, "oferente": OFERENTE})
    assert asignado.status_code == 200, asignado.text
    assert asignado.json()["estado"] == "procesado"
    assert "ventas@quebradaverde.cl" not in asignado.text


def test_enmascarar_correo() -> None:
    from nextbrick_estudio.ingesta_api import enmascarar_correo
    assert enmascarar_correo("Ventas <ventas@quebradaverde.cl>") == "v***@quebradaverde.cl"
    assert enmascarar_correo("ana@lumen.cl") == "a***@lumen.cl"
    assert enmascarar_correo("Sin correo") == "***"
    assert enmascarar_correo("") == "" and enmascarar_correo(None) == ""


def test_descartar_un_correo_sin_licitacion_o_con_error(cliente: TestClient) -> None:
    sin = cliente.post(WEBHOOK, json=_correo(asunto="Hola"), headers=CABECERA).json()
    malo = [{"nombre": "c.csv", "tipo": "text/csv",
             "contenido_base64": base64.b64encode(b"hola;mundo\n1;2\n").decode()}]
    err = cliente.post(WEBHOOK, json=_correo(adjuntos=malo), headers=CABECERA).json()
    assert (sin["estado"], err["estado"]) == ("sin_licitacion", "error")

    r = cliente.post(f"{BANDEJA}/{sin['id']}/descartar", json={"motivo": "Spam", "autor": "Ana"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert (d["estado"], d["motivo"], d["estado_anterior"]) == ("descartado", "Spam",
                                                                 "sin_licitacion")
    assert d["descartado_en"] and "descartado_por" not in d
    sin_cuerpo = cliente.post(f"{BANDEJA}/{err['id']}/descartar")
    assert sin_cuerpo.status_code == 200 and sin_cuerpo.json()["estado"] == "descartado"
    estados = {c["id"]: c["estado"] for c in cliente.get(BANDEJA).json()}
    assert estados[sin["id"]] == estados[err["id"]] == "descartado"

    # descartado ya no se asigna ni se vuelve a descartar; nada se cargó
    asignar = cliente.post(f"{BANDEJA}/{sin['id']}/asignar",
                           json={"licitacion_id": LICITACION, "oferente": OFERENTE})
    assert asignar.status_code == 409
    assert cliente.post(f"{BANDEJA}/{sin['id']}/descartar").status_code == 409
    assert _n_cotizaciones(cliente) == 5
    eventos = cliente.get(f"{BASE}/auditoria").json()
    lista = eventos["eventos"] if isinstance(eventos, dict) else eventos
    ev = next(e for e in lista if e["accion"] == "descartar_correo" and e["objetivo"] == sin["id"])
    assert ev["autor"] == "Ana" and ev["antes"]["estado"] == "sin_licitacion"


def test_no_se_descarta_un_correo_procesado_ni_uno_que_no_existe(cliente: TestClient) -> None:
    ok = cliente.post(WEBHOOK, json=_correo(), headers=CABECERA).json()
    assert ok["estado"] == "procesado" and ok["corrida_agente_id"]
    assert cliente.post(f"{BANDEJA}/{ok['id']}/descartar").status_code == 409
    assert cliente.post(f"{BANDEJA}/no-existe/descartar").status_code == 404


def test_la_corrida_de_un_correo_lleva_canal_correo(cliente: TestClient) -> None:
    ok = cliente.post(WEBHOOK, json=_correo(), headers=CABECERA).json()
    corrida = cliente.get(f"{BASE}/licitaciones/{LICITACION}/corridas/{ok['corrida_agente_id']}")
    assert corrida.status_code == 200 and corrida.json()["canal"] == "correo"


class _MotorFalso:
    """Motor falso (el modelo es un borde externo): pide una herramienta inocua, nunca cierra."""

    proveedor, modelo = "openai", "falso"

    def __init__(self, system: str, pedido: str, specs: tuple[dict, ...]) -> None:
        self.system, self.pedido, self.turnos = system, pedido, 0

    def turno(self, resultados: list, timeout: float):
        from nextbrick_estudio.agente_modelo import Llamada, Turno
        self.turnos += 1
        return Turno("", (Llamada("k", "precio_historico",
                                  {"motivo": "m", "codigo": "NB-RSE-ACE-100", "region": "05"}),))


def test_el_correo_corre_el_agente_enfocado_en_su_oferente(
        uf: ValorUF, monkeypatch: pytest.MonkeyPatch) -> None:
    from nextbrick_estudio import agente_foco
    monkeypatch.setenv("INGESTA_SECRETO", SECRETO)
    motores: list[_MotorFalso] = []

    def fabrica(system: str, pedido: str, specs: tuple[dict, ...]) -> _MotorFalso:
        motores.append(_MotorFalso(system, pedido, specs))
        return motores[-1]

    servicio = crear_servicio_demo(uf=uf)
    bandeja = BandejaMemoria()
    app = FastAPI()
    app.include_router(crear_router(lambda: servicio, redactor=lambda: None,
                                    interprete=lambda: None, bandeja_correo=lambda: bandeja,
                                    fabrica_motor=fabrica,
                                    limite_ingesta=LimitePorIP(maximo=100)), prefix=BASE)
    cliente = TestClient(app)
    ok = cliente.post(WEBHOOK, json=_correo(), headers=CABECERA).json()
    assert ok["estado"] == "procesado"
    (motor,) = motores  # una sola corrida por correo, enfocada
    assert motor.system == agente_foco.SYSTEM_FOCO and OFERENTE in motor.pedido
    assert motor.turnos == agente_foco.MAX_ITERACIONES_FOCO  # tope corto, no el de la completa
    corrida = cliente.get(
        f"{BASE}/licitaciones/{LICITACION}/corridas/{ok['corrida_agente_id']}").json()
    assert corrida["alcance"] == f"cotizacion:{OFERENTE}" and corrida["canal"] == "correo"


def test_sin_modelo_el_correo_corre_el_guion_enfocado(cliente: TestClient) -> None:
    ok = cliente.post(WEBHOOK, json=_correo(), headers=CABECERA).json()
    corrida = cliente.get(
        f"{BASE}/licitaciones/{LICITACION}/corridas/{ok['corrida_agente_id']}").json()
    assert corrida["alcance"] == f"cotizacion:{OFERENTE}" and corrida["llamadas_modelo"] == 0


def test_bandeja_resume_lo_que_dejo_un_correo_procesado(cliente: TestClient) -> None:
    procesado = cliente.post(WEBHOOK, headers=CABECERA, json=_correo()).json()
    sin = cliente.post(WEBHOOK, headers=CABECERA,
                       json=_correo(asunto="Cotización alcantarillado")).json()
    [adjunto] = procesado["adjuntos"]
    esperado = {"adjuntos_cargados": 1, "partidas": adjunto["partidas_leidas"],
                "hallazgos_nuevos": adjunto["hallazgos_nuevos"]}
    assert esperado["partidas"] == 15 and esperado["hallazgos_nuevos"] > 0
    assert procesado["resumen"] == esperado and sin["resumen"] is None
    por_id = {c["id"]: c for c in cliente.get(BANDEJA).json()}
    assert por_id[procesado["id"]]["resumen"] == esperado
    assert por_id[sin["id"]]["resumen"] is None
    assert set(por_id[procesado["id"]]["resumen"]) == {"adjuntos_cargados", "partidas",
                                                       "hallazgos_nuevos"}
    asignado = cliente.post(f"{BANDEJA}/{sin['id']}/asignar",
                            json={"licitacion_id": LICITACION, "oferente": OFERENTE}).json()
    assert asignado["resumen"]["adjuntos_cargados"] == 1


def test_oferente_invitado_luego_adjunto_luego_dominio_legible() -> None:
    invitados_ = [("Tubos del Sur Ltda.", "contacto@tubosdelsur.cl")]
    # 1) invitado, por correo o dominio, aunque el adjunto diga otra cosa
    assert oferente_de("ventas@tubosdelsur.cl", [], invitados_,
                       del_adjunto="Otro Nombre SpA") == "Tubos del Sur Ltda."
    # 2) sin invitado: el proveedor del adjunto (y si es un conocido, el nombre conocido)
    assert oferente_de("Juan Pérez <jp@tubosdelsur.cl>", [], (),
                       del_adjunto="TUBOS DEL SUR SpA") == "TUBOS DEL SUR SpA"
    assert oferente_de("jp@otrodominio.cl", ["Hidro Norte"], (),
                       del_adjunto="Hidro Norte SpA") == "Hidro Norte"
    # 3) último recurso: el dominio escrito como nombre
    assert oferente_de("ventas@tubosdelsur.cl", []) == "Tubos del Sur"
    assert oferente_de("ventas@aguas-claras.cl", []) == "Aguas Claras"
    assert oferente_de("ventas@xyzqw.cl", []) == "Xyzqw"


def test_proveedor_se_lee_de_la_cabecera_del_adjunto() -> None:
    from nextbrick_estudio.oferente_adjunto import proveedor_del_adjunto
    demo = Path(__file__).resolve().parents[1] / "demo" / "mirador-sanitarias" / "cotizaciones"
    assert proveedor_del_adjunto("HN-2291.csv", (demo / "HN-2291.csv").read_bytes()) \
        == "Hidro Norte SpA"
    assert proveedor_del_adjunto("COT-RDP-0412.xlsx",
                                 (demo / "COT-RDP-0412.xlsx").read_bytes()) \
        == "REDES DEL PACÍFICO LTDA."
    etiqueta = "Proveedor:;Tubos del Sur;;;\nDescripcion;Unid;Cantidad;P.U.;Total\nX;m;1;2;2\n"
    assert proveedor_del_adjunto("c.csv", etiqueta.encode()) == "Tubos del Sur"
    assert proveedor_del_adjunto("c.csv", EJEMPLO.read_bytes()) is None  # no hay razón social
    assert proveedor_del_adjunto("c.pdf", b"%PDF-1.4") is None
    assert proveedor_del_adjunto("c.xlsx", b"no es un excel") is None


def test_correo_sin_invitado_usa_el_proveedor_del_adjunto(cliente: TestClient) -> None:
    contenido = ("Proveedor: Tubos del Sur SpA;;;;\n"
                 + EJEMPLO.read_text(encoding="utf-8").split("\n", 1)[1]).encode()
    adjuntos = [{"nombre": "cot.csv", "tipo": "text/csv",
                 "contenido_base64": base64.b64encode(contenido).decode()}]
    r = cliente.post(WEBHOOK, headers=CABECERA, json=_correo(
        adjuntos=adjuntos, de="Juan Pérez <jperez@tubosdelsur.cl>"))
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "procesado"
    assert r.json()["oferente"] == "Tubos del Sur SpA"


def _partes_del_ejemplo(n: int) -> list[dict]:
    """El CSV de ejemplo partido en `n` adjuntos (por capítulo), cada uno con su encabezado."""
    filas = EJEMPLO.read_text(encoding="utf-8").splitlines()
    cabeza, cuerpo = filas[:2], filas[2:-1]
    tam = -(-len(cuerpo) // n)
    return [{"nombre": f"cotizacion-cap{k + 1}.csv", "tipo": "text/csv",
             "contenido_base64": base64.b64encode(
                 ("\n".join([*cabeza, *cuerpo[k * tam:(k + 1) * tam]]) + "\n").encode()).decode()}
            for k in range(n)]


def test_varios_adjuntos_del_mismo_oferente_se_combinan_en_una_version(
        cliente: TestClient) -> None:
    """Oferta partida por capítulo en un mismo correo: antes cada adjunto reemplazaba al
    anterior (versión nueva) y quedaban omisiones falsas de lo que venía en los otros."""
    r = cliente.post(WEBHOOK, json=_correo(adjuntos=_partes_del_ejemplo(3)), headers=CABECERA)
    assert r.status_code == 200, r.text
    correo = r.json()
    assert correo["estado"] == "procesado"
    assert [a["estado"] for a in correo["adjuntos"]] == ["cargado"] * 3
    assert sum(a["partidas_leidas"] for a in correo["adjuntos"]) == 15
    assert {a["version"] for a in correo["adjuntos"]} == {correo["adjuntos"][0]["version"]}
    lic = cliente.get(f"{BASE}/licitaciones/{LICITACION}").json()
    [cot] = [c for c in lic["cotizaciones"] if c["oferente"] == OFERENTE]
    assert cot["neto_ofertado"] == 183_458_800
    omisiones = [h for h in cliente.get(f"{BASE}/licitaciones/{LICITACION}/hallazgos").json()
                 if h["oferente"] == OFERENTE and h["tipo"] == "omision"]
    assert omisiones == []
    versiones = cliente.get(f"{BASE}/licitaciones/{LICITACION}/cotizaciones/{OFERENTE}/versiones")
    assert len(versiones.json()["versiones"]) == 1


def test_un_adjunto_ilegible_no_bota_a_los_demas(cliente: TestClient) -> None:
    malo = {"nombre": "firma.csv", "tipo": "text/csv",
            "contenido_base64": base64.b64encode(b"hola\n").decode()}
    r = cliente.post(WEBHOOK, json=_correo(adjuntos=[*_partes_del_ejemplo(2), malo]),
                     headers=CABECERA)
    assert [a["estado"] for a in r.json()["adjuntos"]] == ["cargado", "cargado", "error"]
