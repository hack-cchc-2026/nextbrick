"""El agente que revisa una licitación: el modelo elige herramientas, el código hace las cuentas.

Loop: el modelo pide herramientas (`agente_herramientas`), el código las corre y le devuelve el
JSON, hasta que llama `terminar`, se cumplen `MAX_ITERACIONES` turnos o se acaba el tiempo
(`TIEMPO_TOTAL_S`, pensado para el límite de Vercel). Cada turno del modelo reserva un cupo del
tope diario (`gasto`); sin cupo, se corta.

Sin proveedor (o si el modelo no alcanza a dar ni un paso) corre el **modo guion**: las mismas
herramientas en un orden fijo, para que la demo nunca quede vacía (`modo: "guion"`).

Cada paso queda en la bitácora `{n, pensamiento_corto, herramienta, argumentos,
resultado_resumido, personaje}` y la corrida se guarda en el repositorio (`estudio_corridas`).
El agente nunca confirma, descarta ni adjudica: no tiene herramientas para eso.
"""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

from nextbrick_estudio import gasto
from nextbrick_estudio.agente_herramientas import ESPECIFICACIONES, Herramientas, resumir
from nextbrick_estudio.agente_modelo import Llamada, Motor, crear_motor
from nextbrick_estudio.consultas import RedactorLLM
from nextbrick_estudio.servicio import Servicio

logger = logging.getLogger("nextbrick.estudio.agente")

Json = dict[str, Any]
MAX_ITERACIONES = 15
TIEMPO_TOTAL_S = 50.0
TIEMPO_MIN_TURNO_S = 5.0
TIEMPO_MAX_TURNO_S = 25.0

SYSTEM = """Eres analista de estudios de subcontratos en una constructora en Chile. Revisas las \
cotizaciones de una licitación antes de que la persona decida.
Reglas:
- Los números salen SOLO de las herramientas; no calcules ni inventes cifras.
- Cita la fuente (archivo y fila, contrato o referencia) de cada cifra que menciones.
- Si un hallazgo te deja dudas (p. ej. una línea dudosa), usa preguntar_a_la_persona y sigue.
- Nunca confirmas, descartas ni adjudicas: eso lo hace la persona. Tu recomendación es una \
sugerencia de qué mirar y por qué.
- Sé eficiente: pide varias herramientas en un mismo turno cuando no dependan entre sí. \
Termina con terminar(resumen, recomendacion) en español de Chile, breve."""


def pedido_inicial(licitacion_id: str, region: str) -> str:
    return (f"Revisa la licitación {licitacion_id} (región {region}). Mira las cotizaciones, "
            "las alertas, los precios y proveedores que lo ameriten, redacta consultas donde "
            "haga falta, revisa el ranking equilibrado y termina con tu recomendación.")


def _paso(n: int, motivo: str, nombre: str, args: Json, resultado: Json,
          caja: Herramientas) -> Json:
    return {"n": n, "pensamiento_corto": motivo, "herramienta": nombre,
            "argumentos": {k: v for k, v in args.items() if k != "motivo"},
            "resultado_resumido": resumir(nombre, resultado),
            "personaje": caja.personaje(nombre, args), "resultado": resultado}


# --- modo modelo ---------------------------------------------------------------------------


def correr_modelo(motor: Motor, caja: Herramientas, *, max_iteraciones: int = MAX_ITERACIONES,
                  tiempo_total_s: float = TIEMPO_TOTAL_S,
                  reloj: Callable[[], float] = time.monotonic) -> Json:
    """Loop de tool use. Devuelve pasos, resumen, recomendación, llamadas y por qué terminó."""
    inicio = reloj()
    pasos: list[Json] = []
    pendientes: list[tuple[Llamada, Json]] = []
    llamadas = 0
    for _ in range(max_iteraciones):
        restante = tiempo_total_s - (reloj() - inicio)
        if restante < TIEMPO_MIN_TURNO_S:
            return _fin(pasos, llamadas, "tiempo")
        if not gasto.reservar_llamada():
            return _fin(pasos, llamadas, "tope_diario")
        try:
            turno = motor.turno(pendientes, timeout=min(TIEMPO_MAX_TURNO_S, restante))
        except Exception:
            logger.warning("El modelo falló en el turno %d", llamadas + 1, exc_info=True)
            return _fin(pasos, llamadas + 1, "error_modelo")
        llamadas += 1
        if not turno.llamadas:
            return _fin(pasos, llamadas, "sin_terminar", resumen=turno.texto)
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
         recomendacion: str = "") -> Json:
    if not resumen:
        resumen = f"La revisión se cortó ({motivo}) después de {len(pasos)} pasos."
    return {"pasos": pasos, "resumen": resumen, "recomendacion": recomendacion,
            "llamadas_modelo": llamadas, "terminado_por": motivo}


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
    con_ficha = {h["oferente"] for h in caja.servicio.hallazgos(licitacion_id)
                 if h["tipo"] == "ficha_proveedor"}
    for of in (o for o in oferentes if o in con_ficha):
        usar("ficha_proveedor", f"El historial de {of} puede cambiar la lectura", **lic,
             oferente=of)
    for d in dudosas:
        usar("redactar_consulta", "La línea es dudosa: preparo la consulta al oferente", **lic,
             hallazgo_id=d["hallazgo_id"])
        usar("preguntar_a_la_persona", "No adivino el código: lo confirma la persona", **lic,
             hallazgo_id=d["hallazgo_id"],
             pregunta=f"¿«{d['texto_original']}» corresponde a {d['codigo_sugerido']}?")
    rk = usar("ranking", "Veo cómo queda el ranking con el preset equilibrado", **lic,
              preset="equilibrado")
    resumen, recomendacion = _cierre_guion(oferentes, alertas, dudosas, rk)
    usar("terminar", "Cierro la revisión", resumen=resumen, recomendacion=recomendacion)
    return {"pasos": pasos, "resumen": resumen, "recomendacion": recomendacion,
            "llamadas_modelo": 0, "terminado_por": "terminar"}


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
           fabrica: FabricaMotor = crear_motor) -> Json:
    """Una corrida nueva (con modelo si hay, si no guion), lista para guardar."""
    r = servicio.resultado(licitacion_id)
    inicio = time.monotonic()
    caja = Herramientas(servicio, redactor)
    m = fabrica(SYSTEM, pedido_inicial(licitacion_id, r.licitacion.region), ESPECIFICACIONES)
    aviso = None
    if m is not None:
        salida = correr_modelo(m, caja)
        if not salida["pasos"]:
            aviso = f"El modelo no dio ningún paso ({salida['terminado_por']}); corre el guion"
            llamadas = salida["llamadas_modelo"]
            caja = Herramientas(servicio, None)
            salida = {**correr_guion(caja, licitacion_id), "llamadas_modelo": llamadas}
            m = None
    else:
        salida = correr_guion(caja, licitacion_id)
    return {
        "corrida_id": uuid.uuid4().hex[:12], "licitacion_id": licitacion_id,
        "modo": "modelo" if m is not None else "guion",
        "proveedor": m.proveedor if m is not None else None,
        "modelo": m.modelo if m is not None else None,
        "creada_en": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "duracion_s": round(time.monotonic() - inicio, 1),
        **salida, "preguntas": caja.preguntas,
        "llamadas_redactor": caja.llamadas_redactor, "aviso": aviso,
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
                   fabrica: FabricaMotor = crear_motor) -> Json:
    """Sin `nueva`, devuelve la corrida guardada si existe (no gasta). Si no, corre y guarda."""
    if not nueva:
        guardada = ultima(servicio, licitacion_id)
        if guardada is not None:
            return {**guardada, "desde_cache": True}
    corrida = correr(servicio, licitacion_id, redactor(), fabrica)
    try:
        servicio.repo.guardar_corrida(licitacion_id, corrida["corrida_id"], corrida)
    except Exception:
        logger.warning("No se pudo guardar la corrida del agente", exc_info=True)
    return {**corrida, "desde_cache": False}
