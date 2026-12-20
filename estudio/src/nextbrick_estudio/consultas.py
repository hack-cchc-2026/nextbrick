"""Borrador de la consulta al oferente a partir de un hallazgo (trabajo que hoy hace una persona).

La persona revisa y aprueba el borrador: aquí no se persiste ni se envía nada.
Con clave del modelo (Anthropic u OpenAI, ver `llm`) el modelo redacta el texto con SOLO las cifras del hallazgo; después,
con código, se verifica que todo número del borrador esté entre esas cifras (o en los nombres
y la fuente del hallazgo). Si no, o sin clave, o si la llamada falla: plantilla por tipo.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Literal

from pydantic import BaseModel, Field

from nextbrick_estudio import datos_terceros
from nextbrick_estudio.llm import ClienteLLM, Respuesta, crear_cliente, pedir_estructurado
from nextbrick_estudio.numeros import a_numero
from nextbrick_estudio.textos import por_unidad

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


def _cl(valor: float, decimales: int = 1) -> str:
    """Formato chileno: 2409.5 → '2.409,5'; 14119928 → '14.119.928'."""
    texto = f"{valor:,.{decimales}f}" if not float(valor).is_integer() else f"{int(valor):,}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def _cifra(etiqueta: str, valor: float | None, formato: str = "{n} {u}", u: str = "") -> Json | None:
    if valor is None:
        return None
    texto = " ".join(formato.format(n=_cl(valor), u=u).split())  # sin unidad: «38», no «38 »
    return {"etiqueta": etiqueta, "valor": valor, "texto": texto}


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
        lista = [_cifra("precio_unitario_cotizado", h.get("pu_ofertado", v), "${n} {u}", por_unidad(u))]
    elif tipo == "codigo_dudoso":
        lista = [_cifra("cantidad_cotizada", v, u=u)]
    elif tipo == "exclusion":
        lista = [_cifra("cantidad_itemizado", ref, u=u)]
    elif tipo == "validez_corta":
        lista = [_cifra("validez_dias", v, "{n} días")]
    elif tipo == "anticipo_alto":
        lista = [_cifra("anticipo_pct", v, "{n}%")]
    elif tipo == "plazo_mayor":
        lista = [_cifra("plazo_ofertado", v, "{n} días"), _cifra("plazo_estudio", ref, "{n} días")]
    elif tipo == "iva_o_moneda":
        lista = []  # la pregunta es si trae IVA o en qué moneda viene: sin cifras que citar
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


def _con(prefijo: str, valor: str | None, sufijo: str = "") -> str:
    """«prefijo valor sufijo» si hay valor; si no, nada (el borrador no deja huecos)."""
    return f"{prefijo}{valor}{sufijo}" if valor else ""


PLANTILLAS_CONDICIONES = {  # hallazgos de condiciones comerciales (`condiciones_hallazgos`)
    "exclusion": lambda h, c, partida: (
        f"Consulta por exclusión: {partida}",
        f"En las condiciones de su cotización indican «{h.get('texto_original')}», y el "
        f"itemizado pide la partida {partida}{_con(' (', c.get('cantidad_itemizado'), ')')}. "
        "¿Pueden confirmar si la partida queda fuera de su oferta o si está incluida?"),
    "validez_corta": lambda h, c, partida: (
        "Consulta por validez de la oferta",
        f"Su cotización indica una validez{_con(' de ', c.get('validez_dias'))} que vence antes "
        "de la fecha en que esperamos adjudicar. ¿Pueden extender la validez de la oferta?"),
    "anticipo_alto": lambda h, c, partida: (
        "Consulta por anticipo",
        f"Su cotización pide un anticipo{_con(' de ', c.get('anticipo_pct'))}. ¿Pueden evaluar "
        "un anticipo menor o indicar qué garantía lo respalda?"),
    "plazo_mayor": lambda h, c, partida: (
        "Consulta por plazo de ejecución",
        f"Su cotización indica un plazo{_con(' de ', c.get('plazo_ofertado'))} mayor que el que "
        f"considera el estudio{_con(' (', c.get('plazo_estudio'), ')')}. ¿Pueden ajustarse a "
        "ese plazo o indicar qué lo condiciona?"),
}


def _pulir(texto: str) -> str:
    """Sin espacios dobles ni antes de la puntuación, ni paréntesis vacíos."""
    texto = re.sub(r"\(\s*\)", "", texto)
    texto = re.sub(r"[ \t]+([,.;:?!)])", r"\1", texto)
    return re.sub(r"[ \t]{2,}", " ", texto)


def plantilla(h: Json) -> tuple[str, str]:
    """Texto determinista por tipo: lo que se usa sin modelo o si el modelo no pasa la revisión.
    Una cifra que falta no deja hueco: la frase se arma sin ella."""
    c: dict[str, str] = {x["etiqueta"]: x["texto"] for x in cifras(h)}
    partida = h.get("partida_nombre") or h.get("codigo") or "la partida"
    f = h.get("fuente") or {}
    donde = f" ({f['archivo']}, fila {f['fila']})" if f.get("archivo") and f.get("fila") else ""
    tipo = h["tipo"]
    if tipo in ("cantidad_baja", "cantidad_alta"):
        asunto = f"Consulta por cantidad en {partida}"
        cotizada = c.get("cantidad_cotizada") or "una cantidad distinta a la de los demás"
        texto = (f"En la partida {partida}{donde} cotizaron {cotizada}"
                 f"{_con(' y la mediana de los demás oferentes es ', c.get('mediana_otros_oferentes'))}"
                 ". ¿Pueden confirmar la cantidad o indicar si la diferencia está considerada en "
                 "otra partida?")
    elif tipo == "omision":
        asunto = f"Consulta por partida no cotizada: {partida}"
        texto = (f"En su cotización no encontramos la partida {partida}, que los demás oferentes "
                 f"cotizaron{_con(' con una cantidad mediana de ', c.get('mediana_otros_oferentes'))}. "
                 "¿Pueden indicar si está incluida en otra partida o si quedó fuera de su oferta?")
    elif tipo == "global_sin_desglose":
        asunto = f"Solicitud de desglose: {partida}"
        texto = (f"La partida {partida}{donde} viene cotizada como global"
                 f"{_con(' por ', c.get('monto_global'))}, sin desglose"
                 f"{_con(', y el itemizado pide ', c.get('cantidad_itemizado'))}. ¿Nos pueden "
                 "enviar el desglose con cantidades y precios unitarios?")
    elif tipo == "precio_fuera_de_rango":
        asunto = f"Consulta por precio unitario en {partida}"
        texto = (f"En la partida {partida}{donde} cotizaron un precio unitario"
                 f"{_con(' de ', c.get('precio_unitario_cotizado'), ',')} que queda "
                 f"{_lado_del_rango(h)} el rango que manejamos para esta partida. ¿Pueden "
                 "confirmarlo e indicar qué incluye?")
    elif tipo in PLANTILLAS_CONDICIONES:
        asunto, texto = PLANTILLAS_CONDICIONES[tipo](h, c, partida)
    elif tipo == "iva_o_moneda":
        asunto, texto = _plantilla_iva_o_moneda(h, donde)
    else:  # codigo_dudoso
        asunto = f"Consulta por la línea «{h.get('texto_original')}»"
        pregunta = (f"¿Nos confirman que corresponde a {partida}?"
                    if h.get("partida_nombre") or h.get("codigo")
                    else "¿Nos confirman a qué partida del itemizado corresponde?")
        texto = (f"En su cotización{donde} aparece la línea «{h.get('texto_original')}»"
                 f"{_con(' por ', c.get('cantidad_cotizada'))}. {pregunta} Si es otro material o "
                 "diámetro, les pedimos indicarlo.")
    return _pulir(asunto), f"Estimados {h['oferente']}:\n\n{_pulir(texto)}\n\n{FIRMA}"


def _lado_del_rango(h: Json) -> str:
    """«bajo» si el P.U. es menor que la referencia (desvío negativo), «sobre» si es mayor."""
    d = h.get("delta_pct")
    if d is None:
        pu, ref = h.get("pu_ofertado", h.get("valor")), h.get("referencia")
        d = (pu - ref) if pu is not None and ref is not None else 0
    return "bajo" if d < 0 else "sobre"


def _plantilla_iva_o_moneda(h: Json, donde: str) -> tuple[str, str]:
    m = h.get("moneda_iva") or {}
    if m.get("moneda_original") == "USD":
        return ("Consulta: cotización en dólares",
                f"Su cotización{donde} viene en dólares (USD). Para compararla con las demás, "
                "¿nos pueden enviar los mismos valores en pesos chilenos o en UF?")
    if h.get("motivo") == "sospecha_iva" or m.get("iva_original") == "desconocido":
        return ("Consulta: ¿su cotización incluye IVA?",
                f"En su cotización{donde} no encontramos si los valores incluyen IVA. ¿Nos "
                "confirman si son netos o si traen el IVA incluido?")
    partes = (["valores en UF"] if m.get("moneda_original") == "UF" else []) + (
        ["precios con IVA incluido"] if m.get("iva_original") == "incluido" else [])
    leido = " y ".join(partes) or "su moneda e IVA"
    return ("Confirmación de moneda e IVA de su cotización",
            f"Leímos su cotización{donde} con {leido} y la llevamos a pesos netos para "
            "compararla. ¿Nos confirman que es correcto?")


def _instruccion(h: Json, citables: list[Json]) -> str:
    f = h.get("fuente") or {}
    datos = {"oferente": h["oferente"], "tipo_hallazgo": h["tipo"],
             "partida": h.get("partida_nombre"), "texto_en_su_cotizacion": h.get("texto_original"),
             "archivo": f.get("archivo"), "fila": f.get("fila"),
             "cifras": {c["etiqueta"]: c["texto"] for c in citables}}
    if h["tipo"] == "precio_fuera_de_rango":
        datos["precio_respecto_al_rango"] = f"{_lado_del_rango(h)} el rango"
    return (
        "Eres analista de estudio de propuestas de una constructora en Chile. Redacta un correo "
        "breve y cordial, en español de Chile y trato de usted, para pedir al oferente que aclare "
        "este hallazgo de su cotización. Usa SOLO las cifras entregadas, escritas tal cual; no "
        "agregues ningún otro número (ni plazos, ni fechas, ni porcentajes calculados, ni montos "
        "en pesos que no estén). No acuses ni supongas errores: pide confirmar o aclarar. Empieza "
        "con «Estimados» seguido del valor del campo «oferente» y dos puntos, y firma "
        f"«{FIRMA}». Hallazgo:\n\n" + datos_terceros.bloque(datos)
    )


class RedactorLLM:
    """Redacta con el proveedor activo (Anthropic u OpenAI); las cifras se revisan en `consulta`."""

    def __init__(self, llm: ClienteLLM) -> None:
        self._llm = llm

    @property
    def llm(self) -> ClienteLLM:
        """El cliente del proveedor (lo reusa la clasificación de correos)."""
        return self._llm

    def redactar(self, h: Json, citables: list[Json]) -> Respuesta:
        """`salida` es el `BorradorLLM`, o None con el motivo (y `aviso_modelo` si falló)."""
        respuesta = pedir_estructurado(datos_terceros.SISTEMA, _instruccion(h, citables),
                                       BorradorLLM,
                                       cliente=self._llm, max_tokens=MAX_TOKENS)
        if respuesta.salida is None:
            logger.warning("El modelo no redactó la consulta (%s); se usa la plantilla",
                           respuesta.motivo)
        return respuesta


def consulta(h: Json, redactor: RedactorLLM | None) -> Json:
    """Borrador para que la persona lo revise. `generado_por` dice si lo escribió el modelo;
    `aviso_modelo` dice por qué no, si el modelo falló (timeout, 429, pausa…)."""
    citables = cifras(h)
    asunto, cuerpo = plantilla(h)
    generado_por: GeneradoPor = "plantilla"
    respuesta = redactor.redactar(h, citables) if redactor else None
    borrador = respuesta.salida if respuesta is not None else None
    aviso_modelo = respuesta.aviso_modelo if respuesta is not None else None
    if isinstance(borrador, BorradorLLM):
        ajenos = numeros_ajenos(f"{borrador.asunto}\n{borrador.cuerpo}", h, citables)
        if ajenos:
            logger.warning("El borrador del modelo trae números ajenos %s; se usa la plantilla", ajenos)
        else:
            asunto, cuerpo, generado_por = borrador.asunto, borrador.cuerpo, "modelo"
    return {"hallazgo_id": h["id"], "oferente": h["oferente"], "asunto": asunto, "cuerpo": cuerpo,
            "generado_por": generado_por, "aviso_modelo": aviso_modelo,
            "cifras_citadas": citadas(cuerpo, citables)}


def crear_redactor(modelo: str) -> RedactorLLM | None:
    """Con clave, el redactor real; sin clave (o sin SDK), None: queda la plantilla."""
    llm = crear_cliente(modelo)
    return RedactorLLM(llm) if llm is not None else None
