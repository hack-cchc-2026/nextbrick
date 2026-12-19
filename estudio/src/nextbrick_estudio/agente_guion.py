"""Modo guion del agente: las mismas herramientas en un orden fijo, sin modelo. Determinista.

Es lo que corre en la demo cuando no hay key, así que recorre todo lo que mira el agente con
modelo: cotizaciones, ciclo (invitados que faltan, días para el cierre), lectura, comparación,
condiciones comerciales, versiones, precios ya pagados, fichas (con cierres reales), líneas
dudosas (de las cotizaciones y del itemizado del estudio), presupuesto y ranking.

Respeta un tope de pasos (`MAX_PASOS_GUION`) y de tiempo (`TIEMPO_GUION_S`): si se acaban,
salta lo que falte y siempre cierra con `terminar`.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

from nextbrick_estudio.agente_herramientas import Herramientas, etiqueta_condicion, paso
from nextbrick_estudio.textos import FRASE_CIFRAS, plural, porcentaje, porcentaje_dato, variacion

Json = dict[str, Any]
MAX_PASOS_GUION = 30
TIEMPO_GUION_S = 40.0


def _pendientes(dudosas: list[Json]) -> list[Json]:
    return [d for d in dudosas if d.get("estado", "pendiente") == "pendiente"]


class _Bitacora:
    """Lleva los pasos y el presupuesto de pasos y tiempo (reserva uno para `terminar`)."""

    def __init__(self, caja: Herramientas, reloj: Callable[[], float]) -> None:
        self.caja, self.reloj, self.inicio = caja, reloj, reloj()
        self.pasos: list[Json] = []

    def queda(self) -> bool:
        return (len(self.pasos) < MAX_PASOS_GUION - 1
                and self.reloj() - self.inicio < TIEMPO_GUION_S)

    def usar(self, nombre: str, motivo: str, final: bool = False, **args: Any) -> Json:
        if not final and not self.queda():
            return {}
        resultado = self.caja.ejecutar(nombre, args)
        self.pasos = [*self.pasos, paso(len(self.pasos) + 1, motivo, nombre, args, resultado,
                                        self.caja)]
        return resultado


def correr_guion(caja: Herramientas, licitacion_id: str,
                 reloj: Callable[[], float] = time.monotonic) -> Json:
    b = _Bitacora(caja, reloj)
    lic = {"licitacion_id": licitacion_id}
    lista = b.usar("listar_cotizaciones", "Parto viendo quiénes cotizaron y quién falta", **lic)
    cotizaciones = lista.get("cotizaciones", [])
    oferentes = [c["oferente"] for c in cotizaciones]
    dudosas: list[Json] = []
    alertas: list[Json] = []
    for of in oferentes:
        leida = b.usar("leer_cotizacion", f"Leo la cotización de {of}", **lic, oferente=of)
        dudosas = [*dudosas, *leida.get("lineas_dudosas", [])]
    for of in oferentes:
        comp = b.usar("comparar_con_oferentes", f"Comparo a {of} con los demás", **lic,
                      oferente=of)
        alertas = [*alertas, *comp.get("alertas", [])]
    cond = b.usar("condiciones_comerciales", "Reviso plazos, validez, anticipo y exclusiones",
                  **lic) if oferentes else {}
    versiones = [b.usar("versiones_cotizacion", f"{c['oferente']} mandó otra versión: veo qué "
                        "cambió", **lic, oferente=c["oferente"])
                 for c in cotizaciones if (c.get("version") or 1) >= 2]
    region = lista.get("region", "")
    for a in (a for a in alertas if a["tipo"] == "precio_fuera_de_rango"):
        b.usar("precio_historico", f"El precio de {a['codigo']} se sale: miro lo ya pagado",
               codigo=a["codigo"], region=region)
    fichas = _fichas(b, licitacion_id, oferentes)
    _dudosas(b, licitacion_id, _pendientes(dudosas))
    item = _pendientes(lista.get("itemizado_dudosas") or [])
    for d in item:
        b.usar("preguntar_a_la_persona", "Es una línea del itemizado del estudio: su código lo "
               "confirma la persona", **lic, hallazgo_id=d["hallazgo_id"],
               pregunta=f"¿La línea del itemizado «{d['texto_original']}» corresponde a "
                        f"{d['codigo_sugerido']}?")
    pres = b.usar("presupuesto", "Comparo las ofertas con el presupuesto del estudio", **lic) \
        if oferentes else {}
    rk = b.usar("ranking", "Veo cómo queda el ranking con el criterio equilibrado", **lic,
                preset="equilibrado") if oferentes else {}
    datos = {"oferentes": oferentes, "alertas": alertas, "dudosas": _pendientes(dudosas),
             "item": item, "ciclo": lista.get("ciclo") or {}, "condiciones": cond,
             "versiones": versiones, "fichas": fichas, "presupuesto": pres, "ranking": rk}
    resumen, recomendacion = cierre(datos)
    b.usar("terminar", "Cierro la revisión", final=True, resumen=resumen,
           recomendacion=recomendacion)
    return {"pasos": b.pasos, "resumen": resumen, "recomendacion": recomendacion,
            "llamadas_modelo": 0, "terminado_por": "terminar", "aviso_modelo": None}


def _fichas(b: _Bitacora, licitacion_id: str, oferentes: list[str]) -> list[Json]:
    """Fichas de quienes tienen hallazgo de ficha o cierres de contrato reales."""
    con_ficha = {h["oferente"] for h in b.caja.hallazgos(licitacion_id)
                 if h["tipo"] == "ficha_proveedor"}
    salida = []
    for of in oferentes:
        reales = b.caja.cierres_de(of)
        if of not in con_ficha and not reales:
            continue
        motivo = (f"{of} ya tiene contratos cerrados con nosotros: miro cómo terminaron"
                  if reales else f"El historial de {of} puede cambiar la lectura")
        salida = [*salida, b.usar("ficha_proveedor", motivo, licitacion_id=licitacion_id,
                                  oferente=of)]
    return [f for f in salida if f and "error" not in f]


def _dudosas(b: _Bitacora, licitacion_id: str, dudosas: list[Json]) -> None:
    lic = {"licitacion_id": licitacion_id}
    for d in dudosas:
        b.usar("redactar_consulta", "La línea es dudosa: preparo la consulta al oferente", **lic,
               hallazgo_id=d["hallazgo_id"])
        b.usar("preguntar_a_la_persona", "No adivino el código: lo confirma la persona", **lic,
               hallazgo_id=d["hallazgo_id"],
               pregunta=f"¿«{d['texto_original']}» corresponde a {d['codigo_sugerido']}?")


# --- cierre ----------------------------------------------------------------------------------


def _frase_ciclo(ciclo: Json) -> str:
    faltan = [f["nombre"] for f in ciclo.get("faltan") or []]
    if not faltan:
        return ""
    texto = f"Falta{'n' if len(faltan) > 1 else ''} por cotizar {', '.join(faltan)}"
    dias = ciclo.get("dias_para_cierre")
    if ciclo.get("estado") == "vencida":
        return f"{texto} y el cierre ya pasó."
    if dias is not None:
        return f"{texto}; la licitación cierra en {dias} día{'s' if dias != 1 else ''}."
    return f"{texto}."


def _frase_presupuesto(pres: Json) -> str:
    if not pres or pres.get("total_presupuesto_clp") is None:
        return ""
    filas = [(o["corto"], o["vs_presupuesto"]["diferencia_pct"])
             for o in pres.get("oferentes", []) if o.get("vs_presupuesto")]
    if not filas:
        return ""
    bajo = [c for c, pct in filas if pct <= 0]
    marca = " (ficticio)" if pres.get("ficticio") else ""
    menor = min(filas, key=lambda x: x[1])
    quedan = "queda" if len(bajo) == 1 else "quedan"
    base = (f"Contra el presupuesto{marca}, {len(bajo)} de {plural(len(filas), 'oferta')} "
            f"{quedan} bajo él; la más baja es {menor[0]}, que {_frente(menor[1])}.")
    n_bajo = len(pres.get("alertas_presupuesto") or [])
    tienen = "tiene" if n_bajo == 1 else "tienen"
    return base + (f" {plural(n_bajo, 'partida')} {tienen} presupuesto bajo." if n_bajo else "")


def _frente(pct: float) -> str:
    """-3.2 → «queda 3,2 % bajo»; 1.5 → «queda 1,5 % sobre»."""
    if pct == 0:
        return "queda justo en él"
    return f"queda {porcentaje(pct)} {'sobre' if pct > 0 else 'bajo'}"


def _frase_condiciones(cond: Json) -> str:
    marcas = [f"{o['oferente']} ({etiqueta_condicion(h['tipo'])})"
              for o in (cond or {}).get("oferentes", []) for h in o["hallazgos"]]
    return f"Condiciones comerciales a mirar: {', '.join(marcas)}." if marcas else ""


def _frase_versiones(versiones: list[Json]) -> str:
    partes = [f"{v['oferente']} v{v['cambios']['a']}, que "
              f"{variacion(v['cambios']['total']['diferencia_pct'], 'sube', 'baja', 'no cambia')}"
              " frente a su versión anterior"
              for v in versiones if v.get("cambios") and
              v["cambios"]["total"].get("diferencia_pct") is not None]
    return f"Versiones corregidas: {', '.join(partes)}." if partes else ""


def _frase_fichas(fichas: list[Json]) -> str:
    partes = [f"{f['oferente']} cerró {f['cierres_reales'][0]['obra']} con "
              f"{porcentaje_dato(f['cierres_reales'][0]['aumento_obra_pct'])} de aumento"
              for f in fichas if f.get("cierres_reales")]
    return f"Cierres reales: {'; '.join(partes)}." if partes else ""


def cierre(d: Json) -> tuple[str, str]:
    n_dudosas = len(d["dudosas"]) + len(d["item"])
    item = f" ({len(d['item'])} del itemizado)" if d["item"] else ""
    dudosas = plural(n_dudosas, "línea dudosa pendiente", "líneas dudosas pendientes",
                     ninguno="ninguna línea dudosa pendiente")
    alertas = plural(len(d["alertas"]), "alerta", ninguno="ninguna alerta")
    frases = [f"Revisé {plural(len(d['oferentes']), 'cotización', 'cotizaciones')}: {alertas} "
              f"al comparar oferentes y {dudosas}{item}.",
              _frase_ciclo(d["ciclo"]), _frase_presupuesto(d["presupuesto"]),
              _frase_condiciones(d["condiciones"]), _frase_versiones(d["versiones"]),
              _frase_fichas(d["fichas"]), FRASE_CIFRAS]
    resumen = " ".join(f for f in frases if f)
    filas = (d["ranking"] or {}).get("oferentes") or []
    if not filas:
        return resumen, "Revisa los hallazgos pendientes antes de ponderar."
    top = filas[0]
    espera = " y considera esperar a los invitados que faltan" if d["ciclo"].get("faltan") else ""
    recomendacion = (f"Con el criterio {d['ranking']['preset']}, {top['oferente']} queda primero "
                     f"({top['puntaje']} pts). Antes de decidir, resuelve las preguntas "
                     f"pendientes y las consultas a los oferentes{espera}. "
                     "La adjudicación es tuya.")
    return resumen, recomendacion
