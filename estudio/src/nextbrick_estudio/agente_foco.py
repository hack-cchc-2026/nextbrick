"""Corrida enfocada: la que dispara subir una cotización desde la web.

Revisa solo la cotización nueva, no toda la licitación: el código ya deja leída la cotización,
su comparación con los demás oferentes y la ficha del proveedor (son cálculos deterministas, no
necesitan al modelo), y el modelo parte con eso a la vista. Le quedan pocas herramientas
(`NOMBRES_FOCO`), acotadas a ese oferente, a lo más una consulta y un tope corto
(`MAX_ITERACIONES_FOCO` turnos, `TIEMPO_TOTAL_FOCO_S`), para que la subida responda rápido.

La corrida guardada lleva `alcance: "cotizacion:{oferente}"`; la completa, `"licitacion"`.
"""

from __future__ import annotations

import json
from typing import Any

from nextbrick_estudio import datos_terceros
from nextbrick_estudio.agente_herramientas import Herramientas, paso

Json = dict[str, Any]

MAX_ITERACIONES_FOCO = 6
TIEMPO_TOTAL_FOCO_S = 25.0
MAX_PRECIOS_GUION_FOCO = 3
ALCANCE_LICITACION = "licitacion"
PRIORIDAD_CONSULTA = ("precio_fuera_de_rango", "omision", "cantidad_baja", "cantidad_alta",
                      "global_sin_desglose", "codigo_dudoso")

SYSTEM_FOCO = """Eres analista de estudios de subcontratos en una constructora en Chile. Acaba \
de llegar UNA cotización nueva a una licitación y revisas solo esa, rápido.
Ya tienes a la vista su lectura, su comparación con los demás oferentes y la ficha del \
proveedor. Tu trabajo:
1. Si hay precios fuera de rango, pide precio_historico de esos códigos (todos en un mismo turno).
2. Si hay un hallazgo fuerte de esta cotización, redacta a lo más UNA consulta al oferente.
3. Termina con terminar(resumen, recomendacion): el resumen habla de la cotización nueva \
(qué trae, qué se sale, contra quién y contra lo pagado).
Reglas:
- Los números salen SOLO de las herramientas; cita la fuente (archivo y fila, contrato o \
referencia) de cada cifra.
- No revises a los demás oferentes ni rehagas la licitación completa.
- Nunca confirmas, descartas ni adjudicas: eso lo hace la persona.
- Sé breve: pide juntas las herramientas que no dependen entre sí; puedes pedir \
redactar_consulta y terminar en el mismo turno. Español de Chile.
""" + datos_terceros.AVISO_AGENTE


def alcance(oferente: str | None) -> str:
    return f"cotizacion:{oferente}" if oferente else ALCANCE_LICITACION


def previos(caja: Herramientas, licitacion_id: str, oferente: str) -> list[Json]:
    """Lectura, comparación y ficha de la cotización nueva, sin modelo (pasos 1 a 3)."""
    args = {"licitacion_id": licitacion_id, "oferente": oferente}
    plan = (("leer_cotizacion", f"Leo la cotización recién subida de {oferente}"),
            ("comparar_con_oferentes", f"Comparo a {oferente} con los demás oferentes"),
            ("ficha_proveedor", f"Miro la ficha de {oferente}"))
    return [paso(n, motivo, nombre, args, caja.ejecutar(nombre, args), caja)
            for n, (nombre, motivo) in enumerate(plan, start=1)]


def pedido(licitacion_id: str, region: str, oferente: str, pasos: list[Json]) -> str:
    datos = {p["herramienta"]: p["resultado"] for p in pasos}
    return (f"Llegó la cotización de {oferente} a la licitación {licitacion_id} "
            f"(región {region}). Esto ya lo calculé con las herramientas:\n"
            f"{json.dumps(datos, ensure_ascii=False, default=str)}\n"
            "Revisa solo esta cotización y termina.")


def _alerta_fuerte(pasos: list[Json]) -> Json | None:
    """El hallazgo que más amerita consulta: por tipo y, dentro del tipo, por desvío."""
    alertas = [a for p in pasos if p["herramienta"] == "comparar_con_oferentes"
               for a in p["resultado"].get("alertas", [])]
    dudosas = [{"hallazgo_id": d["hallazgo_id"], "tipo": "codigo_dudoso", "delta_pct": None}
               for p in pasos if p["herramienta"] == "leer_cotizacion"
               for d in p["resultado"].get("lineas_dudosas", [])]
    candidatas = [a for a in [*alertas, *dudosas] if a["tipo"] in PRIORIDAD_CONSULTA]
    if not candidatas:
        return None
    return min(candidatas, key=lambda a: (PRIORIDAD_CONSULTA.index(a["tipo"]),
                                          -abs(a.get("delta_pct") or 0)))


def guion(caja: Herramientas, licitacion_id: str, oferente: str, region: str) -> Json:
    """La corrida enfocada sin modelo: mismas herramientas, orden fijo, determinista."""
    pasos = previos(caja, licitacion_id, oferente)

    def usar(nombre: str, motivo: str, **args: Any) -> Json:
        nonlocal pasos
        resultado = caja.ejecutar(nombre, args)
        pasos = [*pasos, paso(len(pasos) + 1, motivo, nombre, args, resultado, caja)]
        return resultado

    fuera = [a for p in pasos if p["herramienta"] == "comparar_con_oferentes"
             for a in p["resultado"].get("alertas", []) if a["tipo"] == "precio_fuera_de_rango"]
    for a in fuera[:MAX_PRECIOS_GUION_FOCO]:
        usar("precio_historico", f"El precio de {a['codigo']} se sale: miro lo ya pagado",
             codigo=a["codigo"], region=region)
    fuerte = _alerta_fuerte(pasos)
    if fuerte is not None:
        usar("redactar_consulta", "Es el hallazgo más fuerte: preparo la consulta al oferente",
             licitacion_id=licitacion_id, hallazgo_id=fuerte["hallazgo_id"])
    resumen, recomendacion = cierre(oferente, pasos)
    usar("terminar", "Cierro la revisión de la cotización nueva", resumen=resumen,
         recomendacion=recomendacion)
    return {"pasos": pasos, "resumen": resumen, "recomendacion": recomendacion,
            "llamadas_modelo": 0, "terminado_por": "terminar", "aviso_modelo": None}


def cierre(oferente: str, pasos: list[Json]) -> tuple[str, str]:
    leida = next((p["resultado"] for p in pasos if p["herramienta"] == "leer_cotizacion"), {})
    comp = next((p["resultado"] for p in pasos
                 if p["herramienta"] == "comparar_con_oferentes"), {})
    n_alertas = comp.get("n_alertas", 0)
    n_dudosas = len(leida.get("lineas_dudosas", []))
    consulta = any(p["herramienta"] == "redactar_consulta" and "error" not in p["resultado"]
                   for p in pasos)
    resumen = (f"Revisé la cotización nueva de {oferente}: {leida.get('n_lineas', 0)} líneas, "
               f"{n_alertas} alertas contra los demás oferentes y {n_dudosas} líneas dudosas. "
               "Todas las cifras salen de las herramientas.")
    recomendacion = ("Revisa los hallazgos de esta cotización"
                     + (" y el borrador de consulta antes de enviarlo" if consulta else "")
                     + ". La adjudicación es tuya.")
    return resumen, recomendacion


def renumerar(previos_: list[Json], pasos: list[Json]) -> list[Json]:
    """Los pasos del modelo van después de los que ya hizo el código."""
    return [*previos_, *({**p, "n": len(previos_) + i} for i, p in enumerate(pasos, start=1))]
