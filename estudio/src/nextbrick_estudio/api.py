"""Router FastAPI del estudio (pasos 01–06). `api/index.py` lo monta en `/api/estudio`.

Rutas (contrato en `web/js/api.js`):
  GET  /licitaciones                           listado: las demo (`demo: true`) y las creadas
  POST /licitaciones                           multipart: crea una licitación con su itemizado
                                               (ver `licitaciones_creadas`; máx. 5/min/IP)
  DELETE /licitaciones/{id}                    borra una licitación creada (las demo: 403)
  GET  /licitaciones/{id}                      licitación y estado de los pasos
  POST /licitaciones/{id}/copiar               {nombre, obra?, region?, especialidad?,
                                               criterio_mandante?, autor?}: copia el itemizado
                                               (sin cotizaciones ni decisiones; ver
                                               `copiar_licitacion`; comparte el límite de crear)
  GET  /licitaciones/{id}/novedades?desde=     novedades derivadas (ver `api_novedades`)
  GET  /novedades?desde=                       las últimas 50 de todas las licitaciones
  GET  /licitaciones/{id}/hallazgos            hallazgos de los pasos 03, 04 y 05
  GET  /licitaciones/{id}/condiciones          cuadro de condiciones comerciales por oferente
                                               (plazo, validez, pago, anticipo, garantías,
                                               reajuste, IVA, exclusiones; ver `condiciones`)
  POST /licitaciones/{id}/hallazgos/{hid}/consulta  borrador de consulta al oferente (no envía;
                                               se guarda; máx. 10 por minuto por IP -> 429)
  POST /licitaciones/{id}/hallazgos/{hid}/consulta/enviada|respuesta  ciclo de la consulta
  GET  /licitaciones/{id}/consultas            (ver `api_consultas`)
  POST /hallazgos/{id}/decision                {decision: confirmar|descartar, codigo?}
  GET  /licitaciones/{id}/ranking?preset=      ranking del paso 06
  POST /licitaciones/{id}/adjudicacion         {oferente, criterio?}: registra la decisión de la persona
  POST /licitaciones/{id}/reiniciar           borra decisiones, adjudicación, sinónimos aprendidos,
                                               cotizaciones subidas y corridas del agente (demo)
  GET|POST /licitaciones/{id}/reiniciar-demo  obra de demo a un punto conocido, mismo id
                                               (ver `reinicio_demo`)
  POST /licitaciones/{id}/cotizaciones         multipart `archivo` (xlsx/csv/pdf, máx. 5 MB),
                                               `oferente` y `rut?`: la lee, la suma (o reemplaza la del
                                               mismo oferente) y corre el agente enfocado en esa
                                               cotización (máx. 3/min/IP).
                                               Cada subida es una versión nueva (`version`,
                                               `version_anterior`; ver `api_versiones`)
  GET  /licitaciones/{id}/cotizaciones/{oferente}/versiones[/diff], POST .../versiones/{n}/vigente
  POST|GET /licitaciones/{id}/rondas, POST /licitaciones/{id}/rondas/{n}/cerrar
                                               versiones y rondas de mejor oferta (api_versiones)
  POST /licitaciones/{id}/agente?nueva=1       corre el agente con herramientas (sin `nueva`
                                               devuelve la corrida guardada; nueva: máx. 3/min/IP)
  GET  /licitaciones/{id}/agente               última corrida del agente (404 si no hay)
  GET  /licitaciones/{id}/corridas[/{corrida_id}]  corridas guardadas (ver `api_corridas`)
  POST /licitaciones/{id}/cotizaciones/{oferente}/normalizacion  {moneda?, iva?}: corrige la
                                               moneda/IVA detectados (ver api_normalizacion)
  GET  /licitaciones/{id}/cuadro.xlsx?criterio=  cuadro comparativo en Excel (Resumen, Partidas,
                                               Hallazgos) para adjuntar a la adjudicación
  GET  /licitaciones/{id}/informe.pdf?criterio=  informe de adjudicación en PDF para firmar
  GET|PUT /licitaciones/{id}/presupuesto      ofertas contra el presupuesto del estudio (ver
                                               `api_presupuesto`)
  GET  /licitaciones/{id}/contexto-cad         contrato con la extensión CAD (pasos 07–10)
  GET  /precios-publicos                       códigos NB con precios públicos MINVU/SERVIU
  GET  /precios-publicos/{codigo}              rango y fuentes públicas de un código (respaldo)
  Auditoría y sinónimos: ver `api_auditoria`. Las acciones que escriben aceptan `autor`
  opcional (en el cuerpo o en la cabecera `X-Autor`) y dejan un evento en la auditoría.
  PATCH /licitaciones/{id}, /licitaciones/{id}/invitados[...]  ciclo de vida: cierre, estado,
                                               invitados y recordatorios (ver `api_invitados`)
  POST /historico/precios | /historico/proveedores, GET /historico, DELETE /historico/cargado
                                               histórico real de la empresa (ver historico_api)
  POST /ingesta/correo, GET /ingesta/bandeja, POST /ingesta/bandeja/{id}/asignar
                                               cotizaciones por correo (ver ingesta_api)
  POST|GET /licitaciones/{id}/cierre           paso 11: cierre de contrato (ver cierre_api)
  GET /licitaciones/{id}/respaldo, POST /licitaciones/respaldo
                                               respaldo y restauración (ver api_respaldo)
  GET|POST /catalogo, PATCH|DELETE /catalogo/{codigo}, POST /catalogo/importar
                                               catálogo de partidas administrable (ver api_catalogo)
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel, Field

from nextbrick_estudio import (agente, api_consultas, api_invitados, auditoria,
                               carga_cotizacion, copiar_licitacion, costo, exportar, gasto,
                               ingesta_api, invitados, licitaciones_creadas, precios_publicos,
                               respuesta_oferente, subida, versiones)
from nextbrick_estudio import api_presupuesto
from nextbrick_estudio import origen as origenes
from nextbrick_estudio.agente import FabricaMotor
from nextbrick_estudio.agente_modelo import crear_motor
from nextbrick_estudio.api_auditoria import crear_router_auditoria
from nextbrick_estudio.api_novedades import crear_router_novedades
from nextbrick_estudio.api_corridas import crear_router_corridas
from nextbrick_estudio.cierre_almacen import AlmacenCierres, crear_almacen_cierres
from nextbrick_estudio.cierre_api import crear_router_cierre
from nextbrick_estudio.api_respaldo import crear_router_respaldo
from nextbrick_estudio import obras_base, reinicio_demo, reinicio_total
from nextbrick_estudio.api_catalogo import crear_router_catalogo
from nextbrick_estudio.catalogo_almacen import AlmacenCatalogo, crear_almacen_catalogo
from nextbrick_estudio.api_versiones import crear_router_versiones
from nextbrick_estudio.api_normalizacion import crear_router_normalizacion
from nextbrick_estudio.consultas import RedactorLLM, SinConsulta, crear_redactor
from nextbrick_estudio.config import LICITACIONES_DEMO, LICITACIONES_PRODUCCION
from nextbrick_estudio.historico_almacen import AlmacenHistorico, crear_almacen_historico
from nextbrick_estudio.historico_api import crear_router_historico
from nextbrick_estudio.ingesta_bandeja import Bandeja, crear_bandeja
from nextbrick_estudio.interprete import Interprete, crear_interprete
from nextbrick_estudio.limite import LimitePorIP, ip_de
from nextbrick_estudio.llm import ClienteLLM, crear_cliente
from nextbrick_estudio.modelos import ValorUF
from nextbrick_estudio.pipeline import cargar_recursos, procesar
from nextbrick_estudio.ponderar import PresetDesconocido
from nextbrick_estudio.repositorio import Repositorio, RepositorioMemoria
from nextbrick_estudio.repositorio_factory import crear_repositorio
from nextbrick_estudio.servicio import CodigoInvalido, Decision, NoEncontrado, Servicio
from nextbrick_estudio.subida import ArchivoIlegible, ArchivoMuyGrande, SubidaInvalida
from nextbrick_estudio.uf import obtener_uf
from nextbrick_estudio.uf_api import crear_router_uf

logger = logging.getLogger("nextbrick.estudio.api")

MAX_CORRIDAS_POR_MINUTO = 3
# Datos estáticos (archivos del repo): el navegador y la CDN pueden guardarlos. Nunca en rutas que
# cambian con decisiones, subidas o adjudicaciones.
CACHE_ESTATICO = "public, max-age=300, s-maxage=3600"


MAX_LARGO_CAMPO = 2000  # barrera contra cuerpos enormes; el autor se recorta en `auditoria`


class CuerpoDecision(BaseModel):
    decision: Decision
    autor: str | None = Field(None, max_length=MAX_LARGO_CAMPO)
    codigo: str | None = Field(None, max_length=60)  # código elegido para una línea dudosa


class CuerpoAdjudicacion(BaseModel):
    oferente: str = Field(max_length=MAX_LARGO_CAMPO)
    autor: str | None = Field(None, max_length=MAX_LARGO_CAMPO)
    criterio: str | None = None  # preset con que se adjudica; `preset` es sinónimo
    preset: str | None = None


def crear_servicio_demo(uf: ValorUF | None = None, repo: Repositorio | None = None,
                        historico: AlmacenHistorico | None = None,
                        cierres: AlmacenCierres | None = None,
                        catalogo: AlmacenCatalogo | None = None,
                        carpetas: tuple[Path, ...] = LICITACIONES_DEMO) -> Servicio:
    """Carga la memoria de la empresa y procesa las licitaciones demo de `carpetas` (por
    omisión `LICITACIONES_DEMO`; producción pasa `LICITACIONES_PRODUCCION`, vacía).

    Sin modelo: los datos de la demo son nuestros y se procesan solo con código (diccionario,
    catálogo y sugerencia local), así el arranque no gasta cupo y el resultado es siempre igual.

    La demo se procesa con el diccionario semilla (no con los sinónimos aprendidos) para que
    su partida dudosa salga siempre, en cualquier instancia: lo aprendido queda en el
    repositorio (paso 09) y se ve en `sinonimo_aprendido` del hallazgo."""
    repo = repo or RepositorioMemoria()
    recursos = cargar_recursos()
    uf = uf or obtener_uf(recursos.config.uf)
    resultados = (procesar(carpeta, recursos, uf) for carpeta in carpetas)
    return Servicio(recursos, repo, {r.licitacion.id: r for r in resultados}, historico, cierres,
                    catalogo, uf=uf)


@lru_cache(maxsize=1)
def repositorio_por_defecto() -> Repositorio:
    """Singleton perezoso: elige el repositorio una sola vez (Postgres o, si no responde, memoria)
    y lo usa también para contar las llamadas al modelo y guardar sus respuestas (`gasto`)."""
    repo = crear_repositorio()
    gasto.usar_almacen(repo)
    return repo


@lru_cache(maxsize=1)
def historico_por_defecto() -> AlmacenHistorico:
    """El histórico cargado por la empresa: Postgres si hay `DATABASE_URL`, si no memoria."""
    return crear_almacen_historico()


@lru_cache(maxsize=1)
def catalogo_por_defecto() -> AlmacenCatalogo:
    """Las partidas que agregó o ajustó la empresa: Postgres si hay `DATABASE_URL`, si no memoria."""
    return crear_almacen_catalogo()


@lru_cache(maxsize=1)
def bandeja_por_defecto() -> Bandeja:
    """Correos de la ingesta: Postgres si hay `DATABASE_URL`, si no memoria."""
    return crear_bandeja()


@lru_cache(maxsize=1)
def cierres_por_defecto() -> AlmacenCierres:
    """Los cierres de contrato (paso 11): tabla `estudio_cierres` si hay `DATABASE_URL`."""
    return crear_almacen_cierres()


REINTENTO_UF_S = 60.0


class ServicioDemo:
    """Procesa la demo una vez por instancia, sin modelo (ver `crear_servicio_demo`).

    Si la instancia arrancó con la UF de respaldo (ficticia), cada `REINTENTO_UF_S` segundos
    como mucho vuelve a pedir la UF y, solo si llega la real, reconstruye la demo. El estado
    de la demo (decisiones, adjudicaciones) vive en el repositorio, así que no se pierde."""

    def __init__(self, reloj: Callable[[], float] = time.monotonic) -> None:
        self._reloj = reloj
        self._lock = threading.Lock()
        self._servicio: Servicio | None = None
        self._uf: ValorUF | None = None
        self._ultimo_intento = 0.0

    def __call__(self) -> Servicio:
        with self._lock:
            if self._servicio is None:
                self._construir(self._uf_abriendo_almacenes())
            elif self._uf is not None and self._uf.ficticio and self._toca_reintentar():
                uf = obtener_uf(cargar_recursos().config.uf)
                if not uf.ficticio:
                    logger.info("UF real obtenida; se reconstruye la demo")
                    self._construir(uf)
            return self._servicio  # type: ignore[return-value]

    @staticmethod
    def _uf_abriendo_almacenes() -> ValorUF:
        """Pide la UF mientras otro hilo abre el repositorio y el histórico (Postgres): en frío
        son las dos esperas de red más largas y no dependen una de la otra."""
        with ThreadPoolExecutor(max_workers=1) as hilo:
            almacenes = hilo.submit(_abrir_almacenes)
            uf = obtener_uf(cargar_recursos().config.uf)
            almacenes.result()
        return uf

    def _toca_reintentar(self) -> bool:
        ahora = self._reloj()
        if ahora - self._ultimo_intento < REINTENTO_UF_S:
            return False
        self._ultimo_intento = ahora
        return True

    def _construir(self, uf: ValorUF) -> None:
        self._ultimo_intento = self._reloj()
        repo = repositorio_por_defecto()  # conecta el gasto del modelo antes de cualquier ruta
        self._servicio = crear_servicio_demo(uf=uf, repo=repo, historico=historico_por_defecto(),
                                             cierres=cierres_por_defecto(),
                                             catalogo=catalogo_por_defecto(),
                                             carpetas=LICITACIONES_PRODUCCION)
        self._uf = uf
        obras_base.sembrar_faltantes(self._servicio)  # una base nueva ya las tiene

    def cache_clear(self) -> None:
        with self._lock:
            self._servicio, self._uf = None, None


def _abrir_almacenes() -> None:
    repositorio_por_defecto()
    historico_por_defecto()
    catalogo_por_defecto()


servicio_por_defecto = ServicioDemo()


@lru_cache(maxsize=1)
def redactor_por_defecto() -> RedactorLLM | None:
    """Con clave del modelo (Anthropic u OpenAI) redacta las consultas; sin ella, plantilla."""
    repositorio_por_defecto()
    return crear_redactor(cargar_recursos().config.modelo)


@lru_cache(maxsize=1)
def llm_por_defecto() -> ClienteLLM | None:
    """Resume las respuestas de los oferentes; sin clave, None (primeras líneas)."""
    repositorio_por_defecto()
    return crear_cliente(cargar_recursos().config.modelo)


@lru_cache(maxsize=1)
def interprete_por_defecto() -> Interprete | None:
    """Sugiere códigos para líneas dudosas de cotizaciones subidas (nunca los aplica), o None
    sin clave. Se pide después de `obtener()`, que ya conectó el gasto del modelo al repositorio."""
    return crear_interprete(cargar_recursos().config.modelo)


def uso_llm() -> dict[str, Any]:
    """Llamadas al modelo de hoy, tope diario, tokens y costo estimado, para `/api/salud`."""
    repositorio_por_defecto()
    return {**gasto.uso(), **costo.resumen()}


def _origen_cotizacion(origen: str | None) -> versiones.Origen:
    """Formulario `origen` de la subida: `web` (por omisión) o `api` -> origen de la versión.
    Lanza `SubidaInvalida` (400) con otro valor."""
    try:
        publico = origenes.validar(origen, origenes.DECLARABLES_COTIZACION)
    except ValueError as e:
        raise SubidaInvalida(f"{e} (campo «origen»).") from e
    return origenes.A_VERSION[publico]  # type: ignore[return-value]


def _no_encontrado(e: LookupError) -> HTTPException:
    return HTTPException(status_code=404, detail=str(e).strip("'"))


def crear_router(obtener: Callable[[], Servicio] = servicio_por_defecto,
                 redactor: Callable[[], RedactorLLM | None] = redactor_por_defecto,
                 limite: LimitePorIP | None = None,
                 fabrica_motor: FabricaMotor = crear_motor,
                 limite_agente: LimitePorIP | None = None,
                 interprete: Callable[[], Interprete | None] = interprete_por_defecto,
                 limite_subidas: LimitePorIP | None = None,
                 limite_creaciones: LimitePorIP | None = None,
                 llm_respuestas: Callable[[], ClienteLLM | None] = llm_por_defecto,
                 limite_respuestas: LimitePorIP | None = None,
                 limite_historico: LimitePorIP | None = None,
                 bandeja_correo: Callable[[], Bandeja] = bandeja_por_defecto,
                 limite_ingesta: LimitePorIP | None = None,
                 limite_catalogo: LimitePorIP | None = None,
                 limite_invitados: LimitePorIP | None = None,
                 limite_rondas: LimitePorIP | None = None,
                 limite_sinonimos: LimitePorIP | None = None) -> APIRouter:
    router = APIRouter(tags=["estudio"])
    router.include_router(crear_router_catalogo(obtener, limite_catalogo))
    router.include_router(crear_router_historico(obtener, limite_historico))
    router.include_router(crear_router_uf())
    router.include_router(ingesta_api.crear_router_ingesta(
        obtener, bandeja_correo, interprete, redactor, fabrica_motor, limite_ingesta))
    limite_consultas = limite or LimitePorIP()
    limite_corridas = limite_agente or LimitePorIP(maximo=MAX_CORRIDAS_POR_MINUTO)
    limite_cotizaciones = limite_subidas or LimitePorIP(maximo=MAX_CORRIDAS_POR_MINUTO)

    @router.get("/licitaciones")
    def get_licitaciones() -> list[dict[str, Any]]:
        servicio = obtener()
        return invitados.con_ciclo_lista(servicio, servicio.licitaciones())

    limite_crear = limite_creaciones or LimitePorIP(
        maximo=licitaciones_creadas.MAX_CREACIONES_POR_MINUTO)
    licitaciones_creadas.registrar(router, obtener, limite_crear)
    copiar_licitacion.registrar(router, obtener, limite_crear)
    reinicio_demo.registrar(router, obtener)
    reinicio_total.registrar(router, obtener, bandeja_correo)
    obras_base.registrar(router, obtener)

    @router.get("/licitaciones/{licitacion_id}")
    def get_licitacion(licitacion_id: str) -> dict[str, Any]:
        try:
            servicio = obtener()
            detalle = invitados.con_ciclo(servicio, servicio.licitacion(licitacion_id))
            return {**detalle, "versiones_por_oferente": versiones.resumen_oferentes(
                servicio, licitacion_id)}
        except NoEncontrado as e:
            raise _no_encontrado(e) from e

    @router.get("/licitaciones/{licitacion_id}/hallazgos")
    def get_hallazgos(licitacion_id: str) -> list[dict[str, Any]]:
        try:
            return obtener().hallazgos(licitacion_id)
        except NoEncontrado as e:
            raise _no_encontrado(e) from e

    @router.get("/licitaciones/{licitacion_id}/condiciones")
    def get_condiciones(licitacion_id: str) -> dict[str, Any]:
        try:
            return obtener().condiciones(licitacion_id)
        except NoEncontrado as e:
            raise _no_encontrado(e) from e

    @router.post("/licitaciones/{licitacion_id}/hallazgos/{hallazgo_id}/consulta")
    def post_consulta(licitacion_id: str, hallazgo_id: str, request: Request) -> dict[str, Any]:
        if not limite_consultas.permitir(ip_de(request)):
            raise HTTPException(status_code=429, headers={"Retry-After": "60"}, detail=(
                f"Demasiadas consultas desde tu conexión (máximo {limite_consultas.maximo} por "
                "minuto). Espera un minuto y vuelve a intentarlo."))
        try:
            borrador = obtener().consulta(licitacion_id, hallazgo_id, redactor())
            respuesta_oferente.registrar_borrador(obtener(), licitacion_id, borrador)
            return borrador
        except NoEncontrado as e:
            raise _no_encontrado(e) from e
        except SinConsulta as e:
            raise HTTPException(status_code=422, detail=str(e)) from e

    api_consultas.agregar_rutas(router, obtener, llm_respuestas,
                                limite_respuestas or LimitePorIP())
    api_presupuesto.agregar_rutas(router, obtener)

    api_invitados.agregar_rutas(router, obtener, llm_respuestas,
                                limite_invitados or LimitePorIP())

    @router.post("/hallazgos/{hallazgo_id}/decision")
    def post_decision(hallazgo_id: str, cuerpo: CuerpoDecision,
                      request: Request) -> dict[str, Any]:
        try:
            return auditoria.decidir(obtener(), hallazgo_id, cuerpo.decision,
                                     auditoria.autor_de(request, cuerpo.autor), cuerpo.codigo)
        except NoEncontrado as e:
            raise _no_encontrado(e) from e
        except CodigoInvalido as e:
            raise HTTPException(status_code=422, detail=str(e)) from e

    @router.get("/licitaciones/{licitacion_id}/ranking")
    def get_ranking(licitacion_id: str, preset: str = "equilibrado") -> dict[str, Any]:
        servicio = obtener()
        try:
            rk = servicio.ranking(licitacion_id, preset)
            return {**rk, "versiones_por_oferente": versiones.resumen_oferentes(
                servicio, licitacion_id)}
        except NoEncontrado as e:
            raise _no_encontrado(e) from e
        except PresetDesconocido as e:
            raise HTTPException(status_code=422, detail=(
                f"Preset desconocido: {preset}. Usa uno de {', '.join(servicio.presets())}")) from e

    @router.post("/licitaciones/{licitacion_id}/adjudicacion")
    def post_adjudicacion(licitacion_id: str, cuerpo: CuerpoAdjudicacion,
                          request: Request) -> dict[str, Any]:
        try:
            return auditoria.adjudicar(obtener(), licitacion_id, cuerpo.oferente,
                                       auditoria.autor_de(request, cuerpo.autor),
                                       cuerpo.criterio or cuerpo.preset)
        except NoEncontrado as e:
            raise _no_encontrado(e) from e
        except KeyError as e:
            raise HTTPException(status_code=422, detail=(
                f"Criterio desconocido: {e.args[0]}. "
                f"Usa uno de {', '.join(obtener().presets())}")) from e

    @router.post("/licitaciones/{licitacion_id}/reiniciar")
    def post_reiniciar(licitacion_id: str, request: Request,
                       cuerpo: auditoria.CuerpoAutor | None = None) -> dict[str, Any]:
        autor = auditoria.autor_de(request, cuerpo.autor if cuerpo else None)
        try:
            respuesta = auditoria.reiniciar(obtener(), licitacion_id, autor)
        except NoEncontrado as e:
            raise _no_encontrado(e) from e
        invitados.reiniciar(obtener(), licitacion_id)
        return respuesta

    @router.post("/licitaciones/{licitacion_id}/cotizaciones")
    def post_cotizacion(licitacion_id: str, request: Request,
                        archivo: UploadFile | None = File(None),
                        oferente: str | None = Form(None),
                        autor: str | None = Form(None),
                        rut: str | None = Form(None),
                        origen: str | None = Form(None)) -> dict[str, Any]:
        servicio = obtener()
        try:
            servicio.resultado(licitacion_id)  # 404 antes de leer el archivo
            invitados.exigir_abierta(servicio, licitacion_id)
        except NoEncontrado as e:
            raise _no_encontrado(e) from e
        except invitados.LicitacionCerrada as e:
            raise HTTPException(status_code=409, detail=str(e)) from e
        try:
            nombre_oferente = subida.validar_oferente(oferente)
            rut_oferente = invitados.validar_rut(rut)
            origen_version = _origen_cotizacion(origen)
            if archivo is None:
                raise SubidaInvalida("Falta el archivo de la cotización (campo «archivo»).")
            nombre = subida.nombre_seguro(archivo.filename)
            contenido = subida.validar_contenido(
                nombre, subida.validar_tamano(archivo.file.read(subida.MAX_BYTES + 1)))
        except ArchivoMuyGrande as e:
            raise HTTPException(status_code=413, detail=str(e)) from e
        except (SubidaInvalida, invitados.DatoInvalido) as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
        if not limite_cotizaciones.permitir(ip_de(request)):
            raise HTTPException(status_code=429, headers={"Retry-After": "60"}, detail=(
                f"Demasiadas cotizaciones subidas desde tu conexión (máximo "
                f"{limite_cotizaciones.maximo} por minuto). Espera un minuto."))
        try:
            respuesta = carga_cotizacion.cargar(servicio, licitacion_id, nombre_oferente, nombre,
                                                contenido, interprete(), redactor,
                                                fabrica_motor, rut=rut_oferente,
                                                origen=origen_version)
        except invitados.LicitacionCerrada as e:
            raise HTTPException(status_code=409, detail=str(e)) from e
        except ArchivoIlegible as e:
            raise HTTPException(status_code=422, detail=str(e)) from e
        except carga_cotizacion.ErrorGuardado as e:
            raise HTTPException(status_code=503, detail=str(e)) from e
        corrida = respuesta["corrida_agente"]
        quien = auditoria.autor_de(request, autor)
        auditoria.subir_cotizacion(servicio, licitacion_id, respuesta, nombre, quien)
        auditoria.correr_agente(servicio, licitacion_id, corrida, quien)
        return respuesta

    @router.post("/licitaciones/{licitacion_id}/agente")
    def post_agente(licitacion_id: str, request: Request, nueva: bool = False,
                    cuerpo: auditoria.CuerpoAutor | None = None) -> dict[str, Any]:
        if nueva and not limite_corridas.permitir(ip_de(request)):
            raise HTTPException(status_code=429, headers={"Retry-After": "60"}, detail=(
                f"Demasiadas corridas del agente desde tu conexión (máximo "
                f"{limite_corridas.maximo} por minuto). Espera un minuto."))
        servicio = obtener()
        try:
            corrida = agente.correr_o_cache(servicio, licitacion_id, nueva, redactor,
                                            fabrica_motor, canal="manual")
        except NoEncontrado as e:
            raise _no_encontrado(e) from e
        auditoria.correr_agente(servicio, licitacion_id, corrida,
                                auditoria.autor_de(request, cuerpo.autor if cuerpo else None))
        return corrida

    @router.get("/licitaciones/{licitacion_id}/agente")
    def get_agente(licitacion_id: str) -> dict[str, Any]:
        try:
            corrida = agente.ultima(obtener(), licitacion_id)
        except NoEncontrado as e:
            raise _no_encontrado(e) from e
        if corrida is None:
            raise HTTPException(status_code=404, detail=(
                f"El agente aún no revisa {licitacion_id}: usa POST para correrlo"))
        return {**corrida, "desde_cache": True}

    router.include_router(crear_router_corridas(obtener))

    @router.get("/licitaciones/{licitacion_id}/cuadro.xlsx")
    def get_cuadro_xlsx(licitacion_id: str, criterio: str = "equilibrado") -> Response:
        servicio = obtener()
        try:
            contenido = exportar.cuadro_xlsx(servicio, licitacion_id, criterio)
        except NoEncontrado as e:
            raise _no_encontrado(e) from e
        except PresetDesconocido as e:
            raise HTTPException(status_code=422, detail=(
                f"Criterio desconocido: {criterio}. Usa uno de {', '.join(servicio.presets())}"
            )) from e
        nombre = exportar.nombre_archivo(licitacion_id, criterio)
        return Response(content=contenido, media_type=exportar.MIME_XLSX,
                        headers={"Content-Disposition": f'attachment; filename="{nombre}"'})

    @router.get("/licitaciones/{licitacion_id}/informe.pdf")
    def get_informe_pdf(licitacion_id: str, criterio: str = "equilibrado") -> Response:
        from nextbrick_estudio import informe  # fpdf2 tarda ~0,4 s en importar: solo si se pide

        servicio = obtener()
        try:
            contenido = informe.informe_pdf(servicio, licitacion_id, criterio)
        except NoEncontrado as e:
            raise _no_encontrado(e) from e
        except PresetDesconocido as e:
            raise HTTPException(status_code=422, detail=(
                f"Criterio desconocido: {criterio}. Usa uno de {', '.join(servicio.presets())}"
            )) from e
        nombre = informe.nombre_archivo(licitacion_id, criterio)
        return Response(content=contenido, media_type=informe.MIME_PDF,
                        headers={"Content-Disposition": f'attachment; filename="{nombre}"'})

    @router.get("/licitaciones/{licitacion_id}/contexto-cad")
    def get_contexto_cad(licitacion_id: str, preset: str = "equilibrado") -> dict[str, Any]:
        try:
            return obtener().contexto_cad(licitacion_id, preset)
        except NoEncontrado as e:
            raise _no_encontrado(e) from e
        except KeyError as e:
            raise HTTPException(status_code=422, detail=f"Preset desconocido: {preset}") from e

    @router.get("/precios-publicos")
    def get_precios_publicos(response: Response) -> dict[str, Any]:
        response.headers["Cache-Control"] = CACHE_ESTATICO
        return {"codigos": precios_publicos.codigos(), "nota": precios_publicos.NOTA}

    @router.get("/precios-publicos/{codigo}")
    def get_precio_publico(codigo: str, response: Response) -> dict[str, Any]:
        ref = precios_publicos.referencia(codigo)
        if ref is None:
            raise HTTPException(status_code=404, detail=f"Sin precios públicos para {codigo}")
        response.headers["Cache-Control"] = CACHE_ESTATICO
        return ref

    router.include_router(crear_router_auditoria(obtener, limite_sinonimos))
    router.include_router(crear_router_cierre(obtener))
    router.include_router(crear_router_respaldo(obtener))
    router.include_router(crear_router_novedades(obtener))
    router.include_router(crear_router_versiones(obtener, llm_respuestas, limite_rondas))
    router.include_router(crear_router_normalizacion(obtener))
    return router


router = crear_router()
