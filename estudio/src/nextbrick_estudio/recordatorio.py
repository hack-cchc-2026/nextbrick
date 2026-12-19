"""Borrador del correo de recordatorio a un invitado que todavía no cotiza. No se envía.

Con modelo (Anthropic u OpenAI, vía `llm.estructurado`: caché de respuestas y tope diario de
gasto) el modelo redacta el texto con SOLO los datos entregados; después, con código, se revisa
que todo número del borrador venga de esos datos (fecha de cierre, días, nombres). Si no, sin
modelo o si la llamada falla: plantilla.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from nextbrick_estudio.consultas import FIRMA
from nextbrick_estudio.llm import ClienteLLM, estructurado

logger = logging.getLogger("nextbrick.estudio.recordatorio")

Json = dict[str, Any]
MAX_TOKENS = 1200
_DIGITOS = re.compile(r"\d+")


class BorradorRecordatorio(BaseModel):
    asunto: str = Field(description="Asunto breve del correo")
    cuerpo: str = Field(description="Cuerpo del correo, cordial y breve, con saludo y firma")


def _fecha_texto(fecha_iso: str | None) -> str | None:
    if not fecha_iso:
        return None
    f = datetime.fromisoformat(fecha_iso)
    return f"{f.day:02d}-{f.month:02d}-{f.year} a las {f.hour:02d}:{f.minute:02d} h"


def datos(invitado: Mapping[str, Any], licitacion: Mapping[str, Any],
          ciclo: Mapping[str, Any]) -> Json:
    """Lo único que el borrador puede citar."""
    return {"oferente": invitado["nombre"], "obra": licitacion.get("obra"),
            "licitacion": licitacion.get("nombre"), "fecha_cierre": _fecha_texto(
                ciclo.get("fecha_cierre")), "dias_para_cierre": ciclo.get("dias_para_cierre"),
            "pide": "su cotización completa según el itemizado del estudio (cantidades, "
                    "precios unitarios y total neto), en Excel, CSV o PDF"}


def plantilla(d: Mapping[str, Any]) -> tuple[str, str]:
    obra = f" de la obra {d['obra']}" if d.get("obra") else ""
    asunto = f"Recordatorio: cotización {d.get('licitacion') or ''}{obra}".replace("  ", " ")
    dias = d.get("dias_para_cierre")
    if d.get("fecha_cierre"):
        plazo = f"La recepción de cotizaciones cierra el {d['fecha_cierre']}"
        plazo += f" (en {dias} día{'s' if dias != 1 else ''})." if dias and dias > 0 else "."
    else:
        plazo = "Les agradeceremos enviarla a la brevedad."
    texto = (f"Les recordamos que están invitados a cotizar la licitación "
             f"{d.get('licitacion') or ''}{obra}. A la fecha no hemos recibido su oferta. "
             f"{plazo} Necesitamos {d['pide']}.\n\nSi no van a participar, les agradeceremos "
             "avisarnos para no considerarlos en esta ocasión.")
    return asunto, f"Estimados {d['oferente']}:\n\n{texto}\n\n{FIRMA}"


def _instruccion(d: Mapping[str, Any]) -> str:
    return ("Eres analista de estudio de propuestas de una constructora en Chile. Redacta un "
            "correo breve y cordial, en español de Chile y trato de usted, para recordar a este "
            "oferente invitado que aún no envía su cotización. Usa SOLO los datos entregados; "
            "no agregues números, montos ni fechas que no estén. Si declina, que lo avise. "
            f"Empieza con «Estimados {d['oferente']}:» y firma «{FIRMA}». Datos:\n\n"
            + json.dumps(d, ensure_ascii=False))


def numeros_ajenos(texto: str, d: Mapping[str, Any]) -> list[str]:
    permitidos = set(_DIGITOS.findall(json.dumps(d, ensure_ascii=False) + FIRMA))
    return [n for n in _DIGITOS.findall(texto) if n not in permitidos and n.lstrip("0") not in
            {p.lstrip("0") for p in permitidos}]


def redactar(invitado: Mapping[str, Any], licitacion: Mapping[str, Any],
             ciclo: Mapping[str, Any], cliente: ClienteLLM | None) -> Json:
    """Borrador `{asunto, cuerpo, generado_por}`; `generado_por` es `modelo` o `plantilla`."""
    d = datos(invitado, licitacion, ciclo)
    asunto, cuerpo = plantilla(d)
    generado_por = "plantilla"
    if cliente is not None:
        try:
            salida = estructurado(None, _instruccion(d), BorradorRecordatorio, cliente=cliente,
                                  max_tokens=MAX_TOKENS)
        except Exception:
            logger.warning("El modelo no redactó el recordatorio", exc_info=True)
            salida = None
        if salida is None:
            logger.warning("Sin borrador del modelo: se usa la plantilla del recordatorio")
        elif numeros_ajenos(f"{salida.asunto}\n{salida.cuerpo}", d):
            logger.warning("El recordatorio del modelo trae números ajenos; se usa la plantilla")
        else:
            asunto, cuerpo, generado_por = salida.asunto, salida.cuerpo, "modelo"
    return {"asunto": asunto, "cuerpo": cuerpo, "generado_por": generado_por}
