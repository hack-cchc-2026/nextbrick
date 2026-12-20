"""Paso 05 · Recuerda: ficha del proveedor por RUT, con indicadores del Last Planner System.

Cada indicador va a un puntaje 0–1 con la frase que lo explica. Sin dato → puntaje None
(«sin historia», ni bueno ni malo); el paso 06 re-normaliza los pesos sobre lo que sí hay.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from nextbrick_estudio.config import Config
from nextbrick_estudio.modelos import CNC, Contrato, FichaProveedor, Fuente, Indicador, Recepcion
from nextbrick_estudio.textos import porcentaje_dato

PPC_PISO = 50.0          # bajo este PPC el puntaje es 0
AUMENTO_TOPE_PCT = 10.0  # aumento de obra promedio que lleva el puntaje a 0
ATRASO_TOPE_DIAS = 30.0  # atraso promedio que lleva el puntaje a 0
ACCIDENTABILIDAD_BUENA = 2.0
ACCIDENTABILIDAD_MALA = 6.0
RUT_DESCONOCIDO = "sin RUT"  # la web no pide RUT al subir una cotización


def clave_proveedor(rut: str, oferente: str) -> str:
    """Con qué clave se guarda y se busca la ficha. Sin RUT, por nombre: si no, el cierre de un
    oferente sin RUT se le pegaría a todos los demás oferentes sin RUT."""
    return f"{RUT_DESCONOCIDO} · {oferente.strip()}" if rut == RUT_DESCONOCIDO else rut


def cargar_proveedores(ruta: Path) -> dict[str, dict[str, Any]]:
    return json.loads(ruta.read_text(encoding="utf-8"))["proveedores"]


def _acotar(x: float) -> float:
    return round(min(1.0, max(0.0, x)), 3)


def _fuente(dato: Mapping[str, Any] | None) -> Fuente | None:
    return Fuente.model_validate(dato["fuente"]) if dato and dato.get("fuente") else None


def _ind(clave: str, config: Config, puntaje: float | None, explicacion: str,
         fuente: Fuente | None) -> Indicador:
    return Indicador(clave=clave, pilar=config.indicadores[clave], puntaje=puntaje,
                     explicacion=explicacion, fuente=fuente)


def indicador_ppc(reg: Mapping[str, Any] | None, cnc: tuple[CNC, ...], config: Config) -> Indicador:
    ppc = (reg or {}).get("ppc") or {}
    if ppc.get("valor") is None:
        return _ind("ppc", config, None, "Sin historia de plan cumplido", None)
    valor, ref = float(ppc["valor"]), config.ppc_referencia
    causas = ", ".join(f"{c.causa} ({c.semanas})" for c in cnc[:3])
    texto = f"PPC {valor:.0f} % (referencia {ref:.0f} %)" + (f"; CNC: {causas}" if causas else "")
    return _ind("ppc", config, _acotar((valor - PPC_PISO) / (ref - PPC_PISO)), texto, _fuente(ppc))


def adjudicaciones(contratos: tuple[Contrato, ...]) -> tuple[Contrato, ...]:
    """Los contratos con dato de readjudicación (sí o no)."""
    return tuple(c for c in contratos if c.readjudicada is not None)


def texto_readjudicaciones(contratos: tuple[Contrato, ...]) -> str | None:
    """«3 de sus 13 adjudicaciones se readjudicaron a otro proveedor». Neutro: el dato público
    no dice por qué (puede ser que no firmó, no entregó la garantía u otra causa)."""
    con_dato = adjudicaciones(contratos)
    n = sum(1 for c in con_dato if c.readjudicada)
    if not n:
        return None
    total = len(con_dato)
    sus = "su única adjudicación" if total == 1 else f"sus {total} adjudicaciones"
    verbo = "se readjudicó" if n == 1 else "se readjudicaron"
    return f"{n} de {sus} {verbo} a otro proveedor (el motivo no está en el dato público)"


def indicador_readjudicaciones(contratos: tuple[Contrato, ...], fuente: Fuente | None,
                               config: Config) -> Indicador:
    """Respaldo del criterio cumplimiento (`config.respaldos`): la parte de sus adjudicaciones
    públicas que el mandante NO readjudicó a otro. Solo pesa para quien no tiene PPC, aumentos
    ni F30-1. Neutra: el dato público no dice por qué se readjudicó."""
    con_dato = adjudicaciones(contratos)
    if not con_dato:
        return _ind("readjudicaciones", config, None,
                    "Sin adjudicaciones públicas con dato de readjudicación", None)
    n = sum(1 for c in con_dato if c.readjudicada)
    texto = texto_readjudicaciones(contratos) or (
        "Su única adjudicación no se readjudicó" if len(con_dato) == 1
        else f"Ninguna de sus {len(con_dato)} adjudicaciones se readjudicó")
    return _ind("readjudicaciones", config, _acotar(1 - n / len(con_dato)), texto, fuente)


def indicador_aumentos(contratos: tuple[Contrato, ...], fuente: Fuente | None,
                       config: Config) -> Indicador:
    contratos = tuple(c for c in contratos if c.ejecutado)  # solo adjudicados: sin dato
    if not contratos:
        return _ind("aumentos_de_obra", config, None, "Sin contratos anteriores", None)
    con = [c for c in contratos if c.aumento_pct > 0]
    prom = sum(c.aumento_pct for c in contratos) / len(contratos)
    texto = (f"{len(con)} de {len(contratos)} contratos con aumento de obra "
             f"(promedio {porcentaje_dato(prom)})")
    return _ind("aumentos_de_obra", config, _acotar(1 - prom / AUMENTO_TOPE_PCT), texto, fuente)


def indicador_atraso(contratos: tuple[Contrato, ...], fuente: Fuente | None,
                     config: Config) -> Indicador:
    contratos = tuple(c for c in contratos if c.ejecutado)
    if not contratos:
        return _ind("atraso", config, None, "Sin contratos anteriores", None)
    prom = sum(c.atraso_dias for c in contratos) / len(contratos)
    total = sum(c.atraso_dias for c in contratos)
    texto = f"{total} días de atraso en {len(contratos)} contratos (promedio {prom:.0f})"
    return _ind("atraso", config, _acotar(1 - prom / ATRASO_TOPE_DIAS), texto, fuente)


def indicador_accidentabilidad(reg: Mapping[str, Any] | None, config: Config) -> Indicador:
    dato = (reg or {}).get("accidentabilidad") or {}
    if dato.get("tasa") is None:
        return _ind("accidentabilidad", config, None, "Sin certificado de mutualidad", None)
    tasa = float(dato["tasa"])
    rango = ACCIDENTABILIDAD_MALA - ACCIDENTABILIDAD_BUENA
    puntaje = _acotar(1 - (tasa - ACCIDENTABILIDAD_BUENA) / rango)
    return _ind("accidentabilidad", config, puntaje,
                f"Tasa de accidentabilidad {porcentaje_dato(tasa)}", _fuente(dato))


def indicador_f30(reg: Mapping[str, Any] | None, config: Config) -> Indicador:
    dato = (reg or {}).get("f30_1") or {}
    if dato.get("vigente") is None:
        return _ind("f30_1", config, None, "Sin certificado F30-1", None)
    vigente = bool(dato["vigente"])
    texto = "F30-1 vigente" if vigente else "F30-1 no vigente"
    return _ind("f30_1", config, 1.0 if vigente else 0.0, texto, _fuente(dato))


def indicador_residuos(cotizo_residuos: bool | None, archivo: str, config: Config) -> Indicador:
    if cotizo_residuos is None:
        return _ind("residuos", config, None, "El itemizado no pide retiro de residuos", None)
    texto = "Cotizó el retiro de residuos" if cotizo_residuos else "No cotizó el retiro de residuos"
    return _ind("residuos", config, 1.0 if cotizo_residuos else 0.0, texto,
                Fuente(texto=f"Cotización {archivo} contra el itemizado"))


def ficha(recepcion: Recepcion, reg: Mapping[str, Any] | None, cotizo_residuos: bool | None,
          config: Config) -> FichaProveedor:
    cnc = tuple(sorted((CNC.model_validate(c) for c in (reg or {}).get("cnc", [])),
                       key=lambda c: -c.semanas))
    contratos = tuple(Contrato.model_validate(c) for c in (reg or {}).get("contratos", []))
    fuente_contratos = Fuente.model_validate(reg["fuente_contratos"]) if reg and reg.get(
        "fuente_contratos") else None
    ppc = ((reg or {}).get("ppc") or {})
    return FichaProveedor(
        rut=recepcion.rut, oferente=recepcion.oferente, corto=recepcion.corto,
        sin_historia=not contratos and ppc.get("valor") is None,
        ficticio=bool((reg or {}).get("ficticio", True)),
        ppc=ppc.get("valor"), semanas_registradas=ppc.get("semanas"), cnc=cnc, contratos=contratos,
        indicadores=(
            indicador_ppc(reg, cnc, config),
            indicador_aumentos(contratos, fuente_contratos, config),
            indicador_atraso(contratos, fuente_contratos, config),
            indicador_accidentabilidad(reg, config),
            indicador_f30(reg, config),
            *((indicador_readjudicaciones(contratos, fuente_contratos, config),)
              if "readjudicaciones" in config.indicadores else ()),
            indicador_residuos(cotizo_residuos, recepcion.archivo, config),
        ),
        fuente_contratos=fuente_contratos,
        origen_dato=(reg or {}).get("origen_dato", "demo"),
    )
