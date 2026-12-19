"""El modelo lee SOLO la prosa de condiciones que el código no supo interpretar.

`condiciones.extraer` deja en `exclusiones_texto` las frases sobre obligaciones del mandante que
ningún patrón entiende (p. ej. «la rotura de pavimentos la coordinará el mandante con la ITO»).
Aquí se le pide al modelo, vía `llm.estructurado` (caché, tope diario de gasto, timeout y
cortacircuito de la capa existente), que diga qué deja fuera cada frase y, si calza, el código
del itemizado. El código valida todo: índices de frase y códigos que no existen se descartan.
Si no hay modelo o falla, las condiciones vuelven tal cual: texto crudo con
`interpretado_por: "texto"`. Nunca lanza.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping

from pydantic import BaseModel, Field

from nextbrick_estudio.llm import ClienteLLM, estructurado
from nextbrick_estudio.modelos import Condiciones, Exclusion

logger = logging.getLogger("nextbrick.estudio.condiciones_modelo")

MAX_FRASES = 6  # tope de gasto: a lo más estas frases por cotización, en una sola llamada
MAX_LARGO_FRASE = 400
MAX_TOKENS = 800
TIMEOUT_S = 12.0
SISTEMA = ("Eres analista de estudio de propuestas de una constructora en Chile. Lees notas de "
           "cotizaciones de subcontratos y dices qué trabajos deja fuera el oferente (exclusiones "
           "o cosas de cargo del mandante). No inventes: si una frase no excluye nada, omítela.")


class ExclusionLLM(BaseModel):
    frase: int = Field(description="Índice (desde 0) de la frase de donde sale la exclusión")
    texto: str = Field(description="Lo que queda fuera, en pocas palabras")
    codigo: str | None = Field(description="Código del itemizado que calza, o null")


class ExclusionesLLM(BaseModel):
    exclusiones: list[ExclusionLLM]


def _instruccion(frases: list[str], partidas: Mapping[str, str]) -> str:
    return ("Frases de la cotización (índice: texto):\n"
            + "\n".join(f"{i}: {f}" for i, f in enumerate(frases))
            + "\n\nPartidas del itemizado del estudio (código: nombre):\n"
            + json.dumps(dict(partidas), ensure_ascii=False))


def interpretar(cond: Condiciones, partidas: Mapping[str, str],
                cliente: ClienteLLM | None = None) -> Condiciones:
    """Condiciones con la prosa pendiente interpretada por el modelo, o las mismas si no hay
    prosa, no hay modelo o la respuesta no sirve. `partidas`: código → nombre del itemizado."""
    pendientes = cond.exclusiones_texto[:MAX_FRASES]
    if not pendientes:
        return cond
    frases = [n.texto[:MAX_LARGO_FRASE] for n in pendientes]
    try:
        salida = estructurado(SISTEMA, _instruccion(frases, partidas), ExclusionesLLM,
                              cliente=cliente, max_tokens=MAX_TOKENS, timeout=TIMEOUT_S)
    except Exception:  # noqa: BLE001 - el modelo nunca rompe la lectura
        logger.warning("El modelo no pudo interpretar las condiciones", exc_info=True)
        salida = None
    if salida is None:
        return cond.model_copy(update={"interpretado_por": "texto"})
    nuevas = tuple(
        Exclusion(texto=e.texto.strip(), origen=pendientes[e.frase].origen,
                  codigos=(e.codigo,) if e.codigo in partidas else (),
                  interpretado_por="modelo")
        for e in salida.exclusiones if 0 <= e.frase < len(pendientes) and e.texto.strip())
    return cond.model_copy(update={"exclusiones": (*cond.exclusiones, *nuevas),
                                   "interpretado_por": "modelo"})
