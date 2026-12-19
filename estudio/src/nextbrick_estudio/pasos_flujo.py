"""Estado real de cada paso del flujo, calculado con código a partir de los datos.

`pasos` es `{paso: estado}` para 02–06 (estudio), 07–10 (CAD: la vivienda en el lote) y 11
(cierre de contrato); `pasos_detalle` trae lo mismo con un motivo corto en español. Estados:
`pendiente` (aún no se puede hacer), `en_curso` (hay algo por hacer) o `listo`.

Qué mira cada paso:
- 02 recepción: cotizaciones recibidas, invitados que faltan y el ciclo (abierta, vencida...).
- 03 lectura: líneas dudosas sin decidir (de las cotizaciones y del itemizado del estudio).
- 04 comparación: hallazgos del paso 04 sin decidir.
- 05 fichas: hallazgos de ficha de proveedor sin decidir.
- 06 decisión: adjudicación; si no la hay, lo que falta antes de adjudicar (hallazgos y
  consultas al oferente sin responder).
- 07–10 CAD: listos (disponibles) cuando la licitación está adjudicada; si no, pendientes.
- 11 cierre de contrato: listo si ya se registró lo que pasó en la obra; si no, pendiente.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Literal

from nextbrick_estudio.textos import porcentaje_dato

Json = dict[str, Any]
Estado = Literal["pendiente", "en_curso", "listo"]

PASOS_ESTUDIO = ("02", "03", "04", "05", "06")
PASOS_CAD = ("07", "08", "09", "10")
PASO_CIERRE = "11"
PASOS = (*PASOS_ESTUDIO, *PASOS_CAD, PASO_CIERRE)
NOMBRES = {"02": "Recepción de cotizaciones", "03": "Lectura y códigos",
           "04": "Comparación", "05": "Fichas de proveedores", "06": "Ponderación y decisión",
           "07": "CAD: lote", "08": "CAD: vivienda tipo", "09": "CAD: emplazamiento",
           "10": "CAD: entrega", "11": "Cierre de contrato"}
CONSULTAS_ABIERTAS = ("borrador", "enviada")


def _plural(n: int, singular: str, plural: str | None = None) -> str:
    return f"{n} {singular if n == 1 else (plural or singular + 's')}"


def _paso(codigo: str, estado: Estado, motivo: str) -> Json:
    return {"estado": estado, "motivo": motivo, "nombre": NOMBRES[codigo]}


def _cuando_cierra(ciclo: Mapping[str, Any]) -> str:
    dias = ciclo.get("dias_para_cierre")
    if ciclo.get("estado") == "vencida":
        return "el cierre ya pasó"
    if dias is None:
        return "sin fecha de cierre"
    return "cierra hoy" if dias == 0 else f"cierra en {_plural(dias, 'día')}"


def _recepcion(n_cot: int, faltan: Sequence[str], ciclo: Mapping[str, Any]) -> Json:
    estado_lic = ciclo.get("estado")
    if n_cot == 0:
        return _paso("02", "pendiente", f"Aún no llegan cotizaciones; {_cuando_cierra(ciclo)}")
    recibidas = _plural(n_cot, "cotización recibida", "cotizaciones recibidas")
    if faltan and estado_lic in ("abierta", "vencida"):
        falta = f"falta{'n' if len(faltan) > 1 else ''} {', '.join(faltan)}"
        return _paso("02", "en_curso", f"{recibidas}; {falta}; {_cuando_cierra(ciclo)}")
    if estado_lic in ("cerrada", "adjudicada"):
        return _paso("02", "listo", f"{recibidas}; la licitación ya no recibe más")
    return _paso("02", "listo", f"{recibidas}; no faltan invitados")


def _por_decidir(codigo: str, n_cot: int, pendientes: int, que: str, listo: str) -> Json:
    if n_cot == 0:
        return _paso(codigo, "pendiente", "Espera la primera cotización")
    if pendientes:
        return _paso(codigo, "en_curso", f"{_plural(pendientes, que)} por decidir")
    return _paso(codigo, "listo", listo)


def _decision(n_cot: int, hallazgos_pend: int, consultas_abiertas: int,
              adjudicado_a: str | None) -> Json:
    if adjudicado_a:
        return _paso("06", "listo", f"Adjudicada a {adjudicado_a}")
    if n_cot == 0:
        return _paso("06", "pendiente", "Espera las cotizaciones")
    falta = [t for t in (
        _plural(hallazgos_pend, "hallazgo sin decidir", "hallazgos sin decidir")
        if hallazgos_pend else "",
        _plural(consultas_abiertas, "consulta sin responder", "consultas sin responder")
        if consultas_abiertas else "") if t]
    if falta:
        return _paso("06", "en_curso", f"Antes de adjudicar: {' y '.join(falta)}")
    return _paso("06", "en_curso", "Todo revisado: falta adjudicar")


def _cierre(adjudicado_a: str | None, cierre: Mapping[str, Any] | None) -> Json:
    if cierre is not None:
        return _paso("11", "listo", f"Cierre registrado: aumento de obra "
                                    f"{porcentaje_dato(cierre['aumento_obra_pct'])}, atraso "
                                    f"{_plural(int(cierre['atraso_dias']), 'día')}")
    if adjudicado_a:
        return _paso("11", "pendiente", "Adjudicada: falta registrar cómo terminó el contrato")
    return _paso("11", "pendiente", "Se registra cuando termine el contrato adjudicado")


def _cad(codigo: str, adjudicado_a: str | None) -> Json:
    if adjudicado_a:
        return _paso(codigo, "listo", f"Adjudicada a {adjudicado_a}: Cady puede poner la "
                                      "vivienda en el lote")
    return _paso(codigo, "pendiente", "Se abre cuando la licitación esté adjudicada")


def calcular(n_cotizaciones: int, hallazgos: Sequence[Mapping[str, Any]],
             consultas: Sequence[Mapping[str, Any]], ciclo: Mapping[str, Any],
             faltan: Sequence[str], adjudicado_a: str | None,
             cierre: Mapping[str, Any] | None) -> Json:
    """`{"pasos": {paso: estado}, "pasos_detalle": {paso: {estado, motivo, nombre}}}`."""
    pend = [h for h in hallazgos if h.get("estado", "pendiente") == "pendiente"]
    por_paso = {p: sum(1 for h in pend if h.get("paso") == p) for p in ("03", "04", "05")}
    abiertas = sum(1 for c in consultas if c.get("estado") in CONSULTAS_ABIERTAS)
    leidas = _plural(n_cotizaciones, "cotización leída", "cotizaciones leídas")
    detalle = {
        "02": _recepcion(n_cotizaciones, faltan, ciclo),
        "03": _por_decidir("03", n_cotizaciones, por_paso["03"], "línea dudosa",
                           f"{leidas}; sin líneas dudosas pendientes"),
        "04": _por_decidir("04", n_cotizaciones, por_paso["04"], "hallazgo",
                           "Sin hallazgos de comparación pendientes"),
        "05": _por_decidir("05", n_cotizaciones, por_paso["05"], "ficha",
                           "Sin fichas de proveedor pendientes"),
        "06": _decision(n_cotizaciones, len(pend), abiertas, adjudicado_a),
        **{p: _cad(p, adjudicado_a) for p in PASOS_CAD},
        "11": _cierre(adjudicado_a, cierre),
    }
    return {"pasos": {p: detalle[p]["estado"] for p in PASOS}, "pasos_detalle": detalle}
