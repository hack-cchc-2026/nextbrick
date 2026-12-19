"""El agente que revisa una licitación: el modelo elige herramientas, el código hace las cuentas.

Loop: el modelo pide herramientas (`agente_herramientas`), el código las corre y le devuelve el
JSON, hasta que llama `terminar`, se cumplen `MAX_ITERACIONES` turnos o se acaba el tiempo
(`TIEMPO_TOTAL_S`, pensado para el límite de Vercel). Cada turno del modelo reserva un cupo del
tope diario (`gasto`); sin cupo, se corta.

Sin proveedor (o si el modelo no alcanza a dar ni un paso) corre el **modo guion**: las mismas
herramientas en un orden fijo, para que la demo nunca quede vacía (`modo: "guion"`). Si el
modelo falló (timeout, 429, 5xx, clave inválida, sin saldo) la corrida lo dice en
`aviso_modelo`; cada turno tiene `llm_fallas.timeout_agente_s()` segundos (20), recortado a
lo que quede de `TIEMPO_TOTAL_S`, y como mucho un reintento rápido; con el cortacircuito
abierto ni se intenta: va directo al guion.

Cada paso queda en la bitácora `{n, pensamiento_corto, herramienta, argumentos,
resultado_resumido, personaje}` y la corrida se guarda en el repositorio (`estudio_corridas`).
El agente nunca confirma, descarta ni adjudica: no tiene herramientas para eso.

Con `foco` (el oferente de una cotización recién subida) la corrida es enfocada
(`agente_foco`): revisa solo esa cotización, con tope corto, y queda con
`alcance: "cotizacion:{oferente}"`. La corrida completa lleva `alcance: "licitacion"`.
"""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

from nextbrick_estudio import agente_foco, datos_terceros, gasto, llm_fallas
from nextbrick_estudio.agente_herramientas import (ESPECIFICACIONES, ESPECIFICACIONES_FOCO,
                                                   Herramientas, paso)
from nextbrick_estudio.agente_modelo import Llamada, Motor, crear_motor
from nextbrick_estudio.consultas import RedactorLLM
from nextbrick_estudio.servicio import Servicio

logger = logging.getLogger("nextbrick.estudio.agente")

Json = dict[str, Any]
MAX_ITERACIONES = 15
TIEMPO_TOTAL_S = 50.0
TIEMPO_MIN_TURNO_S = 5.0

SYSTEM = """Eres analista de estudios de subcontratos en una constructora en Chile. Revisas las \
cotizaciones de una licitación antes de que la persona decida.
Reglas:
- Los números salen SOLO de las herramientas; no calcules ni inventes cifras.
- Cita la fuente (archivo y fila, contrato o referencia) de cada cifra que menciones.
- Si un oferente tiene versión 2 o más (listar_cotizaciones), usa versiones_cotizacion para \
decir qué corrigió respecto de su versión anterior.
- Si un hallazgo te deja dudas (p. ej. una línea dudosa), usa preguntar_a_la_persona y sigue.
- Nunca confirmas, descartas ni adjudicas: eso lo hace la persona. Tu recomendación es una \
sugerencia de qué mirar y por qué.
- Sé eficiente: pide varias herramientas en un mismo turno cuando no dependan entre sí. \
Termina con terminar(resumen, recomendacion) en español de Chile, breve.
""" + datos_terceros.AVISO_AGENTE


def pedido_inicial(licitacion_id: str, region: str) -> str:
    return (f"Revisa la licitación {licitacion_id} (región {region}). Mira las cotizaciones, "
            "las alertas, los precios y proveedores que lo ameriten, redacta consultas donde "
            "haga falta, revisa el ranking equilibrado y termina con tu recomendación.")


_paso = paso


# --- modo modelo ---------------------------------------------------------------------------


def correr_modelo(motor: Motor, caja: Herramientas, *, max_iteraciones: int = MAX_ITERACIONES,
                  tiempo_total_s: float = TIEMPO_TOTAL_S,
                  reloj: Callable[[], float] | None = None) -> Json:
    """Loop de tool use. Devuelve pasos, resumen, recomendación, llamadas y por qué terminó."""
    reloj = reloj or time.monotonic
    inicio = reloj()
    pasos: list[Json] = []
    pendientes: list[tuple[Llamada, Json]] = []
    llamadas = 0
    for _ in range(max_iteraciones):
        restante = tiempo_total_s - (reloj() - inicio)
        if restante < TIEMPO_MIN_TURNO_S:
            return _fin(pasos, llamadas, "tiempo")
        if llm_fallas.cortacircuito.abierto():
            return _fin(pasos, llamadas, "pausa_modelo", aviso_modelo=llm_fallas.aviso("pausa"))
        if not gasto.reservar_llamada():
            return _fin(pasos, llamadas, "tope_diario")
        try:
            turno = llm_fallas.con_reintento(
                lambda t: motor.turno(pendientes, timeout=t),
                presupuesto_s=min(llm_fallas.timeout_agente_s(), restante))
        except Exception as e:
            motivo = llm_fallas.clasificar(e)
            logger.warning("El modelo falló en el turno %d (%s)", llamadas + 1, motivo,
                           exc_info=True)
            llm_fallas.cortacircuito.falla(motivo)
            return _fin(pasos, llamadas + 1, "error_modelo", aviso_modelo=llm_fallas.aviso(motivo))
        llm_fallas.cortacircuito.exito()
        llamadas += 1
        if not turno.llamadas:  # sin ningún paso, la respuesta no sirve: aviso de formato
            return _fin(pasos, llamadas, "sin_terminar", resumen=turno.texto,
                        aviso_modelo=None if pasos else llm_fallas.aviso("formato"))
        pendientes = []
        for ll in turno.llamadas:
            motivo = str(ll.argumentos.get("motivo") or turno.texto or "")[:240]
            resultado = caja.ejecutar(ll.nombre, ll.argumentos)
            pasos = [*pasos, _paso(len(pasos) + 1, motivo, ll.nombre, ll.argumentos, resultado,
                                   caja)]
            if ll.nombre == "terminar" and "error" not in resultado:
                return _fin(pasos, llamadas, "terminar",
                            resumen=str(ll.argumentos.get("resumen", "")),
                            recomendacion=str(ll.argumentos.get("recomendacion", "")))
            pendientes = [*pendientes, (ll, resultado)]
    return _fin(pasos, llamadas, "max_iteraciones")


def _fin(pasos: list[Json], llamadas: int, motivo: str, resumen: str = "",
         recomendacion: str = "", aviso_modelo: str | None = None) -> Json:
    if not resumen:
        resumen = f"La revisión se cortó ({motivo}) después de {len(pasos)} pasos."
    return {"pasos": pasos, "resumen": resumen, "recomendacion": recomendacion,
            "llamadas_modelo": llamadas, "terminado_por": motivo, "aviso_modelo": aviso_modelo}


# --- modo guion ----------------------------------------------------------------------------


def correr_guion(caja: Herramientas, licitacion_id: str) -> Json:
    """Las mismas herramientas en orden fijo, sin modelo. Determinista."""
    pasos: list[Json] = []

    def usar(nombre: str, motivo: str, **args: Any) -> Json:
        nonlocal pasos
        resultado = caja.ejecutar(nombre, args)
        pasos = [*pasos, _paso(len(pasos) + 1, motivo, nombre, args, resultado, caja)]
        return resultado

    lic = {"licitacion_id": licitacion_id}
    lista = usar("listar_cotizaciones", "Parto viendo quiénes cotizaron", **lic)
    oferentes = [c["oferente"] for c in lista.get("cotizaciones", [])]
    dudosas: list[Json] = []
    alertas: list[Json] = []
    for of in oferentes:
        leida = usar("leer_cotizacion", f"Leo la cotización de {of}", **lic, oferente=of)
        dudosas = [*dudosas, *leida.get("lineas_dudosas", [])]
    for of in oferentes:
        comp = usar("comparar_con_oferentes", f"Comparo a {of} con los demás", **lic, oferente=of)
        alertas = [*alertas, *comp.get("alertas", [])]
    region = lista.get("region", "")
    for a in (a for a in alertas if a["tipo"] == "precio_fuera_de_rango"):
        usar("precio_historico", f"El precio de {a['codigo']} se sale: miro lo ya pagado",
             codigo=a["codigo"], region=region)
    con_ficha = {h["oferente"] for h in caja.hallazgos(licitacion_id)
                 if h["tipo"] == "ficha_proveedor"}
    for of in (o for o in oferentes if o in con_ficha):
        usar("ficha_proveedor", f"El historial de {of} puede cambiar la lectura", **lic,
             oferente=of)
    for d in (d for d in dudosas if d.get("estado", "pendiente") == "pendiente"):
        usar("redactar_consulta", "La línea es dudosa: preparo la consulta al oferente", **lic,
             hallazgo_id=d["hallazgo_id"])
        usar("preguntar_a_la_persona", "No adivino el código: lo confirma la persona", **lic,
             hallazgo_id=d["hallazgo_id"],
             pregunta=f"¿«{d['texto_original']}» corresponde a {d['codigo_sugerido']}?")
    usar("presupuesto", "Comparo las ofertas con el presupuesto del estudio", **lic)
    rk = usar("ranking", "Veo cómo queda el ranking con el preset equilibrado", **lic,
              preset="equilibrado")
    resumen, recomendacion = _cierre_guion(oferentes, alertas, dudosas, rk)
    usar("terminar", "Cierro la revisión", resumen=resumen, recomendacion=recomendacion)
    return {"pasos": pasos, "resumen": resumen, "recomendacion": recomendacion,
            "llamadas_modelo": 0, "terminado_por": "terminar", "aviso_modelo": None}


def _cierre_guion(oferentes: list[str], alertas: list[Json], dudosas: list[Json],
                  rk: Json) -> tuple[str, str]:
    filas = rk.get("oferentes") or []
    resumen = (f"Revisé {len(oferentes)} cotizaciones: {len(alertas)} alertas del paso 04 y "
               f"{len(dudosas)} líneas dudosas. Todas las cifras salen de las herramientas.")
    if not filas:
        return resumen, "Revisa los hallazgos pendientes antes de ponderar."
    top = filas[0]
    recomendacion = (f"Con el preset {rk['preset']}, {top['oferente']} queda primero "
                     f"({top['puntaje']} pts). Antes de decidir, resuelve las preguntas "
                     "pendientes y las consultas a los oferentes. La adjudicación es tuya.")
    return resumen, recomendacion


# --- corrida completa ----------------------------------------------------------------------


FabricaMotor = Callable[[str, str, tuple[Json, ...]], Motor | None]


def correr(servicio: Servicio, licitacion_id: str, redactor: RedactorLLM | None = None,
           fabrica: FabricaMotor = crear_motor, foco: str | None = None) -> Json:
    """Una corrida nueva (con modelo si hay, si no guion), lista para guardar.

    Con `foco`, solo la cotización de ese oferente (la que se acaba de subir)."""
    r = servicio.resultado(licitacion_id)
    inicio = time.monotonic()
    region = r.licitacion.region
    if llm_fallas.cortacircuito.abierto():  # el modelo viene fallando: ni se intenta
        caja = Herramientas(servicio, None, foco=foco)
        aviso = "El modelo está en pausa por fallas seguidas; corre el guion"
        salida = {**_guion(caja, licitacion_id, region, foco),
                  "aviso_modelo": llm_fallas.aviso("pausa")}
        return _corrida(licitacion_id, None, inicio, salida, caja, aviso, foco)
    if foco:
        m, salida, caja, aviso = _correr_foco(servicio, licitacion_id, region, foco, redactor,
                                              fabrica)
    else:
        m, salida, caja, aviso = _correr_completa(servicio, licitacion_id, region, redactor,
                                                  fabrica)
    return _corrida(licitacion_id, m, inicio, salida, caja, aviso, foco)


Salida = tuple[Motor | None, Json, Herramientas, str | None]


def _guion(caja: Herramientas, licitacion_id: str, region: str, foco: str | None) -> Json:
    if foco:
        return agente_foco.guion(caja, licitacion_id, foco, region)
    return correr_guion(caja, licitacion_id)


def _respaldo(servicio: Servicio, licitacion_id: str, region: str, foco: str | None,
              salida: Json) -> Salida:
    """El modelo no dio ningún paso: corre el guion (del mismo alcance) y lo avisa."""
    aviso = f"El modelo no dio ningún paso ({salida['terminado_por']}); corre el guion"
    caja = Herramientas(servicio, None, foco=foco)
    guion = {**_guion(caja, licitacion_id, region, foco),
             "llamadas_modelo": salida["llamadas_modelo"],
             "aviso_modelo": salida["aviso_modelo"]}
    return None, guion, caja, aviso


def _correr_completa(servicio: Servicio, licitacion_id: str, region: str,
                     redactor: RedactorLLM | None, fabrica: FabricaMotor) -> Salida:
    caja = Herramientas(servicio, redactor)
    m = fabrica(SYSTEM, pedido_inicial(licitacion_id, region), ESPECIFICACIONES)
    if m is None:
        return None, correr_guion(caja, licitacion_id), caja, None
    salida = correr_modelo(m, caja)
    if not salida["pasos"]:
        return _respaldo(servicio, licitacion_id, region, None, salida)
    return m, salida, caja, None


def _correr_foco(servicio: Servicio, licitacion_id: str, region: str, oferente: str,
                 redactor: RedactorLLM | None, fabrica: FabricaMotor) -> Salida:
    """Lectura, comparación y ficha las hace el código; el modelo parte con eso a la vista,
    con tope corto y menos esfuerzo de razonamiento."""
    caja = Herramientas(servicio, redactor, foco=oferente)
    previos = agente_foco.previos(caja, licitacion_id, oferente)
    m = fabrica(agente_foco.SYSTEM_FOCO,
                agente_foco.pedido(licitacion_id, region, oferente, previos),
                ESPECIFICACIONES_FOCO)
    if m is None:
        caja = Herramientas(servicio, None, foco=oferente)
        return None, agente_foco.guion(caja, licitacion_id, oferente, region), caja, None
    con_esfuerzo = getattr(m, "con_esfuerzo", None)
    m = con_esfuerzo() if callable(con_esfuerzo) else m
    salida = correr_modelo(m, caja, max_iteraciones=agente_foco.MAX_ITERACIONES_FOCO,
                           tiempo_total_s=agente_foco.TIEMPO_TOTAL_FOCO_S)
    if not salida["pasos"]:
        return _respaldo(servicio, licitacion_id, region, oferente, salida)
    pasos = agente_foco.renumerar(previos, salida["pasos"])
    if salida["terminado_por"] != "terminar":  # se cortó: el cierre igual habla de la nueva
        resumen, recomendacion = agente_foco.cierre(oferente, pasos)
        salida = {**salida, "resumen": resumen, "recomendacion": recomendacion}
    return m, {**salida, "pasos": pasos}, caja, None


def _corrida(licitacion_id: str, m: Motor | None, inicio: float, salida: Json,
             caja: Herramientas, aviso: str | None, foco: str | None = None) -> Json:
    return {
        "corrida_id": uuid.uuid4().hex[:12], "licitacion_id": licitacion_id,
        "modo": "modelo" if m is not None else "guion",
        "proveedor": m.proveedor if m is not None else None,
        "modelo": m.modelo if m is not None else None,
        "creada_en": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "duracion_s": round(time.monotonic() - inicio, 1),
        **salida, "preguntas": caja.preguntas,
        "llamadas_redactor": caja.llamadas_redactor, "aviso": aviso,
        "alcance": agente_foco.alcance(foco),
    }


def ultima(servicio: Servicio, licitacion_id: str) -> Json | None:
    servicio.resultado(licitacion_id)  # 404 si no existe
    try:
        guardada = servicio.repo.ultima_corrida(licitacion_id)
    except Exception:
        logger.warning("No se pudo leer la última corrida del agente", exc_info=True)
        return None
    return dict(guardada) if guardada is not None else None


def correr_o_cache(servicio: Servicio, licitacion_id: str, nueva: bool,
                   redactor: Callable[[], RedactorLLM | None] = lambda: None,
                   fabrica: FabricaMotor = crear_motor, foco: str | None = None) -> Json:
    """Sin `nueva`, devuelve la corrida guardada si existe (no gasta). Si no, corre y guarda.
    Con `foco`, la corrida nueva revisa solo la cotización de ese oferente."""
    if not nueva:
        guardada = ultima(servicio, licitacion_id)
        if guardada is not None:
            return {**guardada, "desde_cache": True}
    corrida = correr(servicio, licitacion_id, redactor(), fabrica, foco)
    try:
        servicio.repo.guardar_corrida(licitacion_id, corrida["corrida_id"], corrida)
    except Exception:
        logger.warning("No se pudo guardar la corrida del agente", exc_info=True)
    return {**corrida, "desde_cache": False}
