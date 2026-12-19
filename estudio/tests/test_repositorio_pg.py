"""El mismo contrato de `Repositorio` contra memoria y contra Postgres.

Postgres sale de `NEXTBRICK_TEST_DATABASE_URL` o, si no está, de un contenedor Docker
desechable (`postgres:16` en el puerto 55432). Sin ninguno de los dos, esos casos se saltan.
Nunca se usa `DATABASE_URL` (producción) ni se imprime una DSN.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
import uuid
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from nextbrick_estudio.repositorio import (  # noqa: E402
    Adjudicacion,
    Repositorio,
    RepositorioMemoria,
)

psycopg = pytest.importorskip("psycopg")

from nextbrick_estudio.repositorio_factory import crear_repositorio  # noqa: E402
from nextbrick_estudio.repositorio_pg import RepositorioPostgres  # noqa: E402

VARIABLE_TEST = "NEXTBRICK_TEST_DATABASE_URL"
PUERTO_DOCKER = 55432
DSN_DOCKER = f"postgresql://postgres:test@localhost:{PUERTO_DOCKER}/postgres"
TABLAS = ("estudio_decisiones", "estudio_adjudicaciones", "estudio_sinonimos",
          "estudio_consultas", "estudio_llm_respuestas", "estudio_llm_uso", "estudio_llm_tokens",
          "estudio_corridas", "estudio_cotizaciones_subidas", "estudio_licitaciones_creadas",
          "estudio_auditoria", "estudio_consultas_oferente", "estudio_presupuestos",
          "estudio_cotizacion_versiones", "estudio_cotizacion_vigente", "estudio_rondas")


def _esperar_postgres(dsn: str, segundos: float = 30) -> bool:
    limite = time.monotonic() + segundos
    while time.monotonic() < limite:
        try:
            with psycopg.connect(dsn, connect_timeout=2):
                return True
        except psycopg.Error:
            time.sleep(0.5)
    return False


def _docker_disponible() -> bool:
    if shutil.which("docker") is None:
        return False
    return subprocess.run(["docker", "info"], capture_output=True, check=False).returncode == 0


@pytest.fixture(scope="session")
def dsn_prueba() -> Iterator[str]:
    dsn = os.environ.get(VARIABLE_TEST, "").strip()
    if dsn:
        if dsn == os.environ.get("DATABASE_URL", "").strip():
            pytest.fail(f"{VARIABLE_TEST} apunta a la misma base que DATABASE_URL: no se prueba "
                        "contra producción")
        yield dsn
        return
    if not _docker_disponible():
        pytest.skip(f"Sin {VARIABLE_TEST} ni Docker: se saltan los casos de Postgres")
    nombre = f"nextbrick-estudio-pg-{uuid.uuid4().hex[:8]}"
    arranque = subprocess.run(
        ["docker", "run", "--rm", "-d", "--name", nombre, "-p", f"{PUERTO_DOCKER}:5432",
         "-e", "POSTGRES_PASSWORD=test", "postgres:16"],
        capture_output=True, text=True, check=False,
    )
    if arranque.returncode != 0:
        pytest.skip(f"No se pudo levantar Postgres en Docker: {arranque.stderr.strip()[:200]}")
    try:
        if not _esperar_postgres(DSN_DOCKER):
            pytest.skip("Postgres en Docker no respondió a tiempo")
        yield DSN_DOCKER
    finally:
        subprocess.run(["docker", "stop", nombre], capture_output=True, check=False)


def _borrar_tablas(dsn: str) -> None:
    with psycopg.connect(dsn, autocommit=True) as conexion:
        for tabla in TABLAS:
            conexion.execute(f"DROP TABLE IF EXISTS {tabla}")  # nombres fijos, no input


def _tablas_existentes(dsn: str) -> set[str]:
    with psycopg.connect(dsn) as conexion:
        filas = conexion.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = current_schema() AND table_name = ANY(%s)",
            (list(TABLAS),),
        ).fetchall()
    return {fila[0] for fila in filas}


@pytest.fixture(params=["memoria", "postgres"])
def nuevo_repo(request: pytest.FixtureRequest) -> Callable[[], Repositorio]:
    """Fábrica: cada llamada da otra instancia sobre el mismo almacenamiento limpio."""
    if request.param == "memoria":
        compartido = RepositorioMemoria()
        return lambda: compartido
    dsn = request.getfixturevalue("dsn_prueba")
    _borrar_tablas(dsn)
    return lambda: RepositorioPostgres(dsn)


@pytest.fixture
def repo(nuevo_repo: Callable[[], Repositorio]) -> Repositorio:
    return nuevo_repo()


# --- contrato común ------------------------------------------------------

def test_decision_se_guarda_y_se_lee(repo: Repositorio) -> None:
    repo.guardar_decision("lic-1", "h-1", "confirmada")
    repo.guardar_decision("lic-1", "h-2", "descartada")
    assert dict(repo.decisiones("lic-1")) == {"h-1": "confirmada", "h-2": "descartada"}


def test_decision_se_sobrescribe(repo: Repositorio) -> None:
    repo.guardar_decision("lic-1", "h-1", "pendiente")
    repo.guardar_decision("lic-1", "h-1", "descartada")
    assert dict(repo.decisiones("lic-1")) == {"h-1": "descartada"}


def test_licitacion_sin_decisiones_da_vacio(repo: Repositorio) -> None:
    assert dict(repo.decisiones("no-existe")) == {}
    assert repo.adjudicacion("no-existe") is None


def test_adjudicacion_upsert(repo: Repositorio) -> None:
    primera = Adjudicacion(licitacion="lic-1", oferente="Sanitarias Cordillera",
                           registrada_en="2026-12-18T10:00:00-03:00")
    segunda = Adjudicacion(licitacion="lic-1", oferente="Hidro Norte",
                           registrada_en="2026-12-18T11:00:00-03:00")
    repo.guardar_adjudicacion(primera)
    assert repo.adjudicacion("lic-1") == primera
    repo.guardar_adjudicacion(segunda)
    assert repo.adjudicacion("lic-1") == segunda


def test_adjudicacion_guarda_el_criterio_y_las_viejas_dan_none(repo: Repositorio) -> None:
    vieja = Adjudicacion(licitacion="lic-c", oferente="X", registrada_en="2026-12-18T10:00:00-03:00")
    repo.guardar_adjudicacion(vieja)
    assert repo.adjudicacion("lic-c").criterio is None
    nueva = Adjudicacion(licitacion="lic-c", oferente="Y", registrada_en="2026-12-18T11:00:00-03:00",
                         criterio="precio")
    repo.guardar_adjudicacion(nueva)
    assert repo.adjudicacion("lic-c") == nueva


def test_sinonimos_se_guardan_normalizados(repo: Repositorio) -> None:
    repo.guardar_sinonimo("  Tubería PVC Ø110 mm ", "IS-01")
    repo.guardar_sinonimo("tuberia pvc d=110", "IS-02")  # misma llave: reemplaza
    assert dict(repo.sinonimos_aprendidos()) == {"tuberia pvc d=110": "IS-02"}


def test_olvidar_sinonimos_borra_solo_esos_textos(repo: Repositorio) -> None:
    repo.guardar_sinonimo("Tubería sanitaria 75 tipo pesado", "NB-ALC-PVC-075")
    repo.guardar_sinonimo("Codo 90", "IS-03")
    repo.olvidar_sinonimos(["TUBERÍA sanitaria 75  tipo pesado"])
    repo.olvidar_sinonimos([])  # no falla sin textos
    assert dict(repo.sinonimos_aprendidos()) == {"codo 90": "IS-03"}


def test_licitaciones_aisladas(repo: Repositorio) -> None:
    repo.guardar_decision("lic-a", "h-1", "confirmada")
    repo.guardar_decision("lic-b", "h-1", "descartada")
    repo.guardar_adjudicacion(Adjudicacion(licitacion="lic-a", oferente="X",
                                           registrada_en="2026-12-18"))
    assert dict(repo.decisiones("lic-a")) == {"h-1": "confirmada"}
    assert dict(repo.decisiones("lic-b")) == {"h-1": "descartada"}
    assert repo.adjudicacion("lic-b") is None


def test_lo_devuelto_no_cambia_con_escrituras_posteriores(repo: Repositorio) -> None:
    repo.guardar_decision("lic-1", "h-1", "confirmada")
    antes = repo.decisiones("lic-1")
    repo.guardar_decision("lic-1", "h-2", "descartada")
    assert dict(antes) == {"h-1": "confirmada"}


def test_reiniciar_borra_decisiones_y_adjudicacion_solo_de_esa_licitacion(
        repo: Repositorio) -> None:
    repo.guardar_decision("lic-a", "h-1", "confirmada")
    repo.guardar_decision("lic-b", "h-1", "descartada")
    repo.guardar_adjudicacion(Adjudicacion(licitacion="lic-a", oferente="X",
                                           registrada_en="2026-12-18"))
    repo.guardar_sinonimo("Codo 90", "IS-03")
    repo.reiniciar("lic-a")
    repo.reiniciar("sin-datos")  # no falla si no hay nada que borrar
    assert dict(repo.decisiones("lic-a")) == {}
    assert repo.adjudicacion("lic-a") is None
    assert dict(repo.decisiones("lic-b")) == {"h-1": "descartada"}
    assert dict(repo.sinonimos_aprendidos()) == {"codo 90": "IS-03"}


def test_persiste_entre_instancias(nuevo_repo: Callable[[], Repositorio]) -> None:
    nuevo_repo().guardar_decision("lic-1", "h-1", "confirmada")
    nuevo_repo().guardar_sinonimo("Codo 90", "IS-03")
    otro = nuevo_repo()
    assert dict(otro.decisiones("lic-1")) == {"h-1": "confirmada"}
    assert dict(otro.sinonimos_aprendidos()) == {"codo 90": "IS-03"}


# --- específicos de Postgres ---------------------------------------------

@pytest.fixture
def dsn_limpia(dsn_prueba: str) -> str:
    _borrar_tablas(dsn_prueba)
    return dsn_prueba


def test_pg_crea_tablas_en_el_primer_uso(dsn_limpia: str) -> None:
    assert _tablas_existentes(dsn_limpia) == set()
    repo = RepositorioPostgres(dsn_limpia)
    assert _tablas_existentes(dsn_limpia) == set()  # perezoso: no conecta al construir
    assert dict(repo.decisiones("lic-1")) == {}
    assert _tablas_existentes(dsn_limpia) == set(TABLAS)
    RepositorioPostgres(dsn_limpia).verificar()  # idempotente sobre tablas existentes


def test_pg_rechaza_estado_invalido(dsn_limpia: str) -> None:
    repo = RepositorioPostgres(dsn_limpia)
    with pytest.raises(ValueError, match="inválido"):
        repo.guardar_decision("lic-1", "h-1", "aprobada")  # type: ignore[arg-type]
    assert dict(repo.decisiones("lic-1")) == {}


def test_pg_lo_devuelto_es_inmutable(dsn_limpia: str) -> None:
    repo = RepositorioPostgres(dsn_limpia)
    repo.guardar_decision("lic-1", "h-1", "confirmada")
    with pytest.raises(TypeError):
        repo.decisiones("lic-1")["h-1"] = "descartada"  # type: ignore[index]


def test_pg_repr_no_muestra_la_dsn(dsn_prueba: str) -> None:
    assert dsn_prueba not in repr(RepositorioPostgres(dsn_prueba))


# --- fábrica -------------------------------------------------------------

def test_fabrica_sin_dsn_usa_memoria(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert isinstance(crear_repositorio(), RepositorioMemoria)


def test_fabrica_con_base_caida_usa_memoria_sin_filtrar_la_dsn(
        caplog: pytest.LogCaptureFixture) -> None:
    dsn = "postgresql://usuario:secreto@127.0.0.1:1/nada"
    assert isinstance(crear_repositorio(dsn), RepositorioMemoria)
    assert "secreto" not in caplog.text
    assert dsn not in caplog.text


def test_fabrica_con_base_viva_usa_postgres(dsn_limpia: str,
                                           monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", dsn_limpia)
    assert isinstance(crear_repositorio(), RepositorioPostgres)


# --- gasto del modelo ----------------------------------------------------

def test_consulta_guardada_sobrevive_a_otra_instancia_y_a_reiniciar(
        nuevo_repo: Callable[[], Repositorio]) -> None:
    borrador = {"hallazgo_id": "h-1", "asunto": "Consulta", "cifras_citadas": [{"valor": 912.0}]}
    nuevo_repo().guardar_consulta("lic-1", "h-1", borrador)
    nuevo_repo().guardar_consulta("lic-1", "h-1", {"asunto": "otra"})  # la primera se queda
    nuevo_repo().reiniciar("lic-1")
    otro = nuevo_repo()
    assert dict(otro.consulta_guardada("lic-1", "h-1")) == borrador
    assert otro.consulta_guardada("lic-1", "h-2") is None


def test_respuesta_del_modelo_persiste(nuevo_repo: Callable[[], Repositorio]) -> None:
    nuevo_repo().guardar_respuesta_llm("clave-1", {"codigo": None, "confianza": 0.0})
    assert dict(nuevo_repo().respuesta_llm("clave-1")) == {"codigo": None, "confianza": 0.0}
    assert nuevo_repo().respuesta_llm("otra") is None


def test_contador_del_modelo_respeta_el_tope_entre_instancias(
        nuevo_repo: Callable[[], Repositorio]) -> None:
    reservas = [nuevo_repo().reservar_llamada_llm("2026-12-18", 2) for _ in range(3)]
    assert reservas == [True, True, False]
    assert nuevo_repo().llamadas_llm("2026-12-18") == 2
    assert nuevo_repo().llamadas_llm("2026-12-19") == 0
    assert nuevo_repo().reservar_llamada_llm("2026-12-19", 0) is False


def test_tokens_del_modelo_se_suman_por_dia_y_modelo_entre_instancias(
        nuevo_repo: Callable[[], Repositorio]) -> None:
    nuevo_repo().sumar_tokens_llm("2026-12-18", "m-1", 100, 20, 5)
    nuevo_repo().sumar_tokens_llm("2026-12-18", "m-1", 10, 2, 0)
    nuevo_repo().sumar_tokens_llm("2026-12-19", "m-1", 1, 1, 1)
    nuevo_repo().sumar_tokens_llm("2026-12-19", "m-2", 7, 3, 0)
    assert {m: dict(t) for m, t in nuevo_repo().tokens_llm("2026-12-18").items()} == {
        "m-1": {"entrada": 110, "salida": 22, "cacheados": 5, "llamadas": 2}}
    assert {m: dict(t) for m, t in nuevo_repo().tokens_llm().items()} == {
        "m-1": {"entrada": 111, "salida": 23, "cacheados": 6, "llamadas": 3},
        "m-2": {"entrada": 7, "salida": 3, "cacheados": 0, "llamadas": 1}}
    assert dict(nuevo_repo().tokens_llm("2026-12-20")) == {}


# --- corridas del agente -------------------------------------------------

def test_corrida_del_agente_persiste_y_reiniciar_la_borra(
        nuevo_repo: Callable[[], Repositorio]) -> None:
    assert nuevo_repo().ultima_corrida("lic-1") is None
    nuevo_repo().guardar_corrida("lic-1", "c-1", {"modo": "guion", "pasos": [{"n": 1}]})
    time.sleep(0.01)
    nuevo_repo().guardar_corrida("lic-1", "c-2", {"modo": "modelo", "pasos": []})
    nuevo_repo().guardar_corrida("lic-2", "c-3", {"modo": "guion", "pasos": []})
    ultima = nuevo_repo().ultima_corrida("lic-1")
    assert ultima is not None and ultima["corrida_id"] == "c-2" and ultima["modo"] == "modelo"
    assert [c["corrida_id"] for c in nuevo_repo().corridas("lic-1")] == ["c-1", "c-2"]
    nuevo_repo().reiniciar("lic-1")
    assert nuevo_repo().ultima_corrida("lic-1") is None
    assert nuevo_repo().corridas("lic-1") == ()
    assert [c["corrida_id"] for c in nuevo_repo().corridas("lic-2")] == ["c-3"]


# --- licitaciones creadas desde la web -----------------------------------

def test_licitacion_creada_persiste_y_se_borra_con_su_estado(
        nuevo_repo: Callable[[], Repositorio]) -> None:
    datos = {"licitacion": {"id": "nueva-1", "nombre": "Nueva"}, "itemizado": [{"x": 1}]}
    assert nuevo_repo().licitacion_creada("nueva-1") is None
    nuevo_repo().guardar_licitacion_creada("nueva-1", datos)
    time.sleep(0.01)
    nuevo_repo().guardar_licitacion_creada("nueva-2", {**datos, "licitacion": {"id": "nueva-2"}})
    assert dict(nuevo_repo().licitacion_creada("nueva-1")) == datos
    assert [d["licitacion"]["id"] for d in nuevo_repo().licitaciones_creadas()] == [
        "nueva-1", "nueva-2"]
    nuevo_repo().guardar_decision("nueva-1", "h-1", "confirmada")
    nuevo_repo().guardar_cotizacion_subida("nueva-1", "acme", {"oferente": "Acme"})
    nuevo_repo().guardar_corrida("nueva-1", "c-n1", {"modo": "guion"})

    assert nuevo_repo().borrar_licitacion_creada("nueva-1") is True
    assert nuevo_repo().borrar_licitacion_creada("nueva-1") is False
    otra = nuevo_repo()
    assert otra.licitacion_creada("nueva-1") is None
    assert otra.decisiones("nueva-1") == {} and otra.cotizaciones_subidas("nueva-1") == ()
    assert otra.ultima_corrida("nueva-1") is None
    assert [d["licitacion"]["id"] for d in otra.licitaciones_creadas()] == ["nueva-2"]


# --- auditoría y sinónimos con autor ---------------------------------------

def _evento(licitacion: str | None, accion: str, autor: str = "NdV") -> dict:
    return {"fecha": "2026-12-19T10:00:00+00:00", "licitacion_id": licitacion,
            "accion": accion, "objetivo": "h-1", "antes": {"estado": "pendiente"},
            "despues": {"estado": "confirmada"}, "autor": autor}


def test_eventos_en_orden_y_por_licitacion(repo: Repositorio) -> None:
    repo.registrar_evento(_evento("lic-a", "decidir_hallazgo"))
    repo.registrar_evento(_evento("lic-b", "adjudicar"))
    repo.registrar_evento(_evento(None, "agregar_sinonimo"))
    repo.registrar_evento(_evento("lic-a", "reiniciar", autor="FM"))
    propios = repo.eventos("lic-a")
    assert [e["accion"] for e in propios] == ["decidir_hallazgo", "reiniciar"]
    assert propios[0]["antes"] == {"estado": "pendiente"} and propios[1]["autor"] == "FM"
    assert propios[0]["fecha"].startswith("2026-12-19T10:00:00")
    assert len(repo.eventos()) == 4


def test_reiniciar_no_borra_la_auditoria(repo: Repositorio) -> None:
    repo.registrar_evento(_evento("lic-a", "decidir_hallazgo"))
    repo.reiniciar("lic-a")
    assert len(repo.eventos("lic-a")) == 1


def test_sinonimos_detalle_guarda_autor(repo: Repositorio) -> None:
    repo.guardar_sinonimo("Codo 90", "IS-03", "NdV")
    repo.guardar_sinonimo("Tee 110", "IS-04")
    detalle = {d["texto_normalizado"]: d for d in repo.sinonimos_detalle()}
    assert (detalle["codo 90"]["codigo"], detalle["codo 90"]["autor"]) == ("IS-03", "NdV")
    assert detalle["tee 110"]["autor"] is None and detalle["codo 90"]["creado_en"]
    repo.olvidar_sinonimos(["codo 90"])
    assert [d["texto_normalizado"] for d in repo.sinonimos_detalle()] == ["tee 110"]


def test_ciclo_de_consulta_al_oferente_persiste_y_reiniciar_lo_borra(
        nuevo_repo: Callable[[], Repositorio]) -> None:
    nuevo_repo().guardar_consulta_oferente("lic-1", "h-1", {"hallazgo_id": "h-1",
                                                           "estado": "borrador"})
    nuevo_repo().guardar_consulta_oferente("lic-1", "h-2", {"hallazgo_id": "h-2",
                                                           "estado": "enviada"})
    nuevo_repo().guardar_consulta_oferente("lic-1", "h-1", {"hallazgo_id": "h-1",
                                                           "estado": "respondida"})
    nuevo_repo().guardar_consulta_oferente("lic-2", "h-9", {"hallazgo_id": "h-9",
                                                           "estado": "enviada"})
    assert [dict(r) for r in nuevo_repo().consultas_oferente("lic-1")] == [
        {"hallazgo_id": "h-1", "estado": "respondida"},
        {"hallazgo_id": "h-2", "estado": "enviada"}]
    nuevo_repo().reiniciar("lic-1")
    assert nuevo_repo().consultas_oferente("lic-1") == ()
    assert len(nuevo_repo().consultas_oferente("lic-2")) == 1


def test_presupuesto_cargado_persiste_y_reiniciar_lo_borra(
        nuevo_repo: Callable[[], Repositorio]) -> None:
    nuevo_repo().guardar_presupuesto_cargado("lic-1", {"partidas": {"NB-A": 100.0},
                                                       "autor": "NV"})
    nuevo_repo().guardar_presupuesto_cargado("lic-2", {"partidas": {"NB-B": 5.0}})
    assert dict(nuevo_repo().presupuesto_cargado("lic-1"))["partidas"] == {"NB-A": 100.0}
    nuevo_repo().reiniciar("lic-1")
    assert nuevo_repo().presupuesto_cargado("lic-1") is None
    assert nuevo_repo().presupuesto_cargado("lic-2") is not None


def test_versiones_rondas_persisten_y_reiniciar_las_borra(
        nuevo_repo: Callable[[], Repositorio]) -> None:
    repo = nuevo_repo()
    repo.guardar_version_cotizacion("lic-v", "redes", 2, {"origen": "subida", "ronda": None})
    repo.guardar_version_cotizacion("lic-v", "redes", 3, {"origen": "correo", "ronda": 1})
    repo.marcar_version_vigente("lic-v", "redes", 2)
    repo.guardar_ronda("lic-v", 1, {"estado": "abierta", "oferentes": ["Redes"]})
    repo.guardar_ronda("lic-v", 1, {"estado": "cerrada", "oferentes": ["Redes"]})
    repo.guardar_cotizacion_subida("lic-v", "redes", {"x": 1})
    repo.borrar_cotizacion_subida("lic-v", "redes")
    otra = nuevo_repo()
    assert [(v["numero"], v["origen"]) for v in otra.versiones_cotizacion("lic-v", "redes")] \
        == [(2, "subida"), (3, "correo")]
    assert otra.version_vigente("lic-v", "redes") == 2
    assert otra.version_vigente("lic-v", "otro") is None
    assert [(r["numero"], r["estado"]) for r in otra.rondas("lic-v")] == [(1, "cerrada")]
    assert otra.cotizaciones_subidas("lic-v") == ()
    otra.reiniciar("lic-v")
    assert otra.versiones_cotizacion("lic-v", "redes") == ()
    assert otra.version_vigente("lic-v", "redes") is None and otra.rondas("lic-v") == ()
