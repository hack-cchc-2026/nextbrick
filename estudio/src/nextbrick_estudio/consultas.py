"""Borrador de la consulta al oferente a partir de un hallazgo (trabajo que hoy hace una persona).

La persona revisa y aprueba el borrador: aquí no se persiste ni se envía nada.
Con `ANTHROPIC_API_KEY` el modelo redacta el texto con SOLO las cifras del hallazgo; después,
con código, se verifica que todo número del borrador esté entre esas cifras (o en los nombres
y la fuente del hallazgo). Si no, o sin clave, o si la llamada falla: plantilla por tipo.
"""

from __future__ import annotations

import json
import logging
import os
import re
from collections import defaultdict
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field

from nextbrick_estudio.numeros import a_numero

logger = logging.getLogger("nextbrick.estudio.consultas")

MAX_TOKENS = 1500
FIRMA = "Saludos cordiales,\nEquipo de Estudio de Propuestas"
_NUMERO = re.compile(r"\d+(?:[.,]\d+)*")
Json = dict[str, Any]
GeneradoPor = Literal["modelo", "plantilla"]


class SinConsulta(ValueError):
    """El tipo de hallazgo no amerita consulta al oferente (p. ej. la ficha del proveedor)."""


class BorradorLLM(BaseModel):
    asunto: str = Field(description="Asunto breve del correo, sin números nuevos")
    cuerpo: str = Field(description="Cuerpo del correo, cordial y breve, con saludo y firma")


class Cliente(Protocol):
    messages: Any


def _cl(valor: float, decimales: int = 1) -> str:
    """Formato chileno: 2409.5 → '2.409,5'; 14119928 → '14.119.928'."""
    texto = f"{valor:,.{decimales}f}" if not float(valor).is_integer() else f"{int(valor):,}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def _cifra(etiqueta: str, valor: float | None, formato: str = "{n} {u}", u: str = "") -> Json | None:
    if valor is None:
        return None
    return {"etiqueta": etiqueta, "valor": valor, "texto": formato.format(n=_cl(valor), u=u)}


def cifras(h: Json) -> list[Json]:
    """Las únicas cifras del hallazgo que el borrador puede citar, ya escritas a la chilena."""
    u, v, ref, d = h.get("unidad") or "", h.get("valor"), h.get("referencia"), h.get("delta_pct")
    tipo = h["tipo"]
    if tipo in ("cantidad_baja", "cantidad_alta"):
        lista = [_cifra("cantidad_cotizada", v, u=u), _cifra("mediana_otros_oferentes", ref, u=u),
                 _cifra("diferencia_pct", abs(d) if d is not None else None, "{n}%")]
    elif tipo == "omision":
        lista = [_cifra("mediana_otros_oferentes", ref, u=u)]
    elif tipo == "global_sin_desglose":
        lista = [_cifra("monto_global", v, "${n}"), _cifra("cantidad_itemizado", ref, u=u)]
    elif tipo == "precio_fuera_de_rango":
        lista = [_cifra("precio_unitario_cotizado", h.get("pu_ofertado", v), "${n} por {u}", u)]
    elif tipo == "codigo_dudoso":
        lista = [_cifra("cantidad_cotizada", v, u=u)]
    else:
        raise SinConsulta(f"El hallazgo {h['id']} ({tipo}) no amerita consulta al oferente")
    return [c for c in lista if c is not None]


def _numeros(texto: str) -> list[float]:
    return [n for n in (a_numero(t) for t in _NUMERO.findall(texto)) if n is not None]


def _contexto(h: Json) -> str:
    """Textos del hallazgo cuyos números (diámetros, filas, nombres) también se pueden citar."""
    f = h.get("fuente") or {}
    partes = (h.get("oferente"), h.get("partida_nombre"), h.get("texto_original"), h.get("codigo"),
              f.get("archivo"), f.get("hoja"), f.get("fila"))
    return " ".join(str(p) for p in partes if p is not None)


def _calza(n: float, permitido: float) -> bool:
    return n in (permitido, round(permitido, 1), round(permitido))


def numeros_ajenos(texto: str, h: Json, citables: list[Json]) -> list[float]:
    """Números del texto que no vienen del hallazgo (lo que el modelo no puede inventar)."""
    permitidos = [c["valor"] for c in citables] + _numeros(_contexto(h))
    return [n for n in _numeros(texto) if not any(_calza(n, p) for p in permitidos)]


def citadas(cuerpo: str, citables: list[Json]) -> list[Json]:
    nums = _numeros(cuerpo)
    return [c for c in citables if any(_calza(n, c["valor"]) for n in nums)]


def plantilla(h: Json) -> tuple[str, str]:
    """Texto determinista por tipo: lo que se usa sin modelo o si el modelo no pasa la revisión."""
    c = defaultdict(lambda: "(sin dato)", {x["etiqueta"]: x["texto"] for x in cifras(h)})
    partida = h.get("partida_nombre") or h.get("codigo") or "la partida"
    f = h.get("fuente") or {}
    donde = f" ({f['archivo']}, fila {f['fila']})" if f.get("archivo") and f.get("fila") else ""
    tipo = h["tipo"]
    if tipo in ("cantidad_baja", "cantidad_alta"):
        asunto = f"Consulta por cantidad en {partida}"
        texto = (f"En la partida {partida}{donde} cotizaron {c['cantidad_cotizada']} y la mediana "
                 f"de los demás oferentes es {c['mediana_otros_oferentes']}. ¿Pueden confirmar la "
                 "cantidad o indicar si la diferencia está considerada en otra partida?")
    elif tipo == "omision":
        asunto = f"Consulta por partida no cotizada: {partida}"
        texto = (f"En su cotización no encontramos la partida {partida}, que los demás oferentes "
                 f"cotizaron con una mediana de {c['mediana_otros_oferentes']}. ¿Pueden indicar si "
                 "está incluida en otra partida o si quedó fuera de su oferta?")
    elif tipo == "global_sin_desglose":
        asunto = f"Solicitud de desglose: {partida}"
        texto = (f"La partida {partida}{donde} viene cotizada como global por {c['monto_global']}, "
                 f"sin desglose, y el itemizado pide {c['cantidad_itemizado']}. ¿Nos pueden enviar "
                 "el desglose con cantidades y precios unitarios?")
    elif tipo == "precio_fuera_de_rango":
        asunto = f"Consulta por precio unitario en {partida}"
        texto = (f"En la partida {partida}{donde} cotizaron un precio unitario de "
                 f"{c['precio_unitario_cotizado']}, que queda sobre el rango que manejamos para "
                 "esta partida. ¿Pueden confirmarlo e indicar qué incluye?")
    else:  # codigo_dudoso
        asunto = f"Consulta por la línea «{h.get('texto_original')}»"
        texto = (f"En su cotización{donde} aparece la línea «{h.get('texto_original')}» por "
                 f"{c['cantidad_cotizada']}. ¿Nos confirman que corresponde a {partida}? Si es otro "
                 "material o diámetro, les pedimos indicarlo.")
    return asunto, f"Estimados {h['oferente']}:\n\n{texto}\n\n{FIRMA}"


def _instruccion(h: Json, citables: list[Json]) -> str:
    f = h.get("fuente") or {}
    datos = {"oferente": h["oferente"], "tipo_hallazgo": h["tipo"],
             "partida": h.get("partida_nombre"), "texto_en_su_cotizacion": h.get("texto_original"),
             "archivo": f.get("archivo"), "fila": f.get("fila"),
             "cifras": {c["etiqueta"]: c["texto"] for c in citables}}
    return (
        "Eres analista de estudio de propuestas de una constructora en Chile. Redacta un correo "
        "breve y cordial, en español de Chile y trato de usted, para pedir al oferente que aclare "
        "este hallazgo de su cotización. Usa SOLO las cifras entregadas, escritas tal cual; no "
        "agregues ningún otro número (ni plazos, ni fechas, ni porcentajes calculados, ni montos "
        "en pesos que no estén). No acuses ni supongas errores: pide confirmar o aclarar. Empieza "
        f"con «Estimados {h['oferente']}:» y firma «{FIRMA}». Hallazgo:\n\n"
        + json.dumps(datos, ensure_ascii=False)
    )


class RedactorClaude:
    def __init__(self, cliente: Cliente, modelo: str) -> None:
        self._cliente = cliente
        self._modelo = modelo

    def redactar(self, h: Json, citables: list[Json]) -> BorradorLLM | None:
        try:
            r = self._cliente.messages.parse(
                model=self._modelo, max_tokens=MAX_TOKENS, output_config={"effort": "low"},
                messages=[{"role": "user", "content": _instruccion(h, citables)}],
                output_format=BorradorLLM,
            )
        except Exception:  # noqa: BLE001 - APIError, red o validación: se usa la plantilla
            logger.warning("El modelo no redactó la consulta; se usa la plantilla", exc_info=True)
            return None
        if r.stop_reason != "end_turn" or not isinstance(r.parsed_output, BorradorLLM):
            logger.warning("El modelo terminó con %s; se usa la plantilla", r.stop_reason)
            return None
        return r.parsed_output


def consulta(h: Json, redactor: RedactorClaude | None) -> Json:
    """Borrador para que la persona lo revise. `generado_por` dice si lo escribió el modelo."""
    citables = cifras(h)
    asunto, cuerpo = plantilla(h)
    generado_por: GeneradoPor = "plantilla"
    borrador = redactor.redactar(h, citables) if redactor else None
    if borrador is not None:
        ajenos = numeros_ajenos(f"{borrador.asunto}\n{borrador.cuerpo}", h, citables)
        if ajenos:
            logger.warning("El borrador del modelo trae números ajenos %s; se usa la plantilla", ajenos)
        else:
            asunto, cuerpo, generado_por = borrador.asunto, borrador.cuerpo, "modelo"
    return {"hallazgo_id": h["id"], "oferente": h["oferente"], "asunto": asunto, "cuerpo": cuerpo,
            "generado_por": generado_por, "cifras_citadas": citadas(cuerpo, citables)}


def crear_redactor(modelo: str) -> RedactorClaude | None:
    """Con clave, el redactor real; sin clave (o sin SDK), None: queda la plantilla."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None
    try:
        import anthropic
    except ImportError:
        logger.warning("SDK de Anthropic no instalado; las consultas salen de la plantilla")
        return None
    return RedactorClaude(anthropic.Anthropic(timeout=30.0, max_retries=1), modelo)
