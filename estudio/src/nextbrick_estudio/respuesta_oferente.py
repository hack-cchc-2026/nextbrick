"""Ciclo de la consulta al oferente: borrador → enviada → respondida. No envía correos.

- El borrador queda registrado al pedirlo (`registrar_borrador`).
- `marcar_enviada` guarda el asunto y cuerpo finales (la persona pudo editarlos) con `canal:
  "manual"`: el correo lo manda la persona desde su casilla.
- `registrar_respuesta` guarda lo que contestó el oferente. Si trae una cifra corregida, el
  `Servicio` la aplica (`correccion_oferente`) y el hallazgo, el precio ajustado y el ranking
  se recalculan (con el `criterio` de ranking que pida la persona; por defecto «equilibrado»);
  el valor original queda en el historial. Si la corrección deja la partida con un hallazgo de
  otro tipo (p. ej. de cantidad baja a alta), ese vuelve en `hallazgo_despues` con
  `hallazgo_cambio_id` e `id_nuevo`, y `cerrado` es false. Con modelo, se resume la respuesta en
  una línea y se propone si el hallazgo queda resuelto, pero el estado lo cambia la persona.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field

from nextbrick_estudio import datos_terceros
from nextbrick_estudio.consultas import SinConsulta, cifras
from nextbrick_estudio.correccion_oferente import Correccion
from nextbrick_estudio.llm import ClienteLLM, pedir_estructurado
from nextbrick_estudio.modelos import Origen
from nextbrick_estudio.ponderar import PresetDesconocido
from nextbrick_estudio.repositorio import Repositorio
from nextbrick_estudio.textos import tipo_hallazgo

logger = logging.getLogger("nextbrick.estudio.respuesta_oferente")

Json = dict[str, Any]
EstadoConsulta = Literal["borrador", "enviada", "respondida"]
CANAL = "manual"
MAX_RESUMEN = 300
LINEAS_RESUMEN = 2
MAX_TOKENS = 600
PRESET_RANKING = "equilibrado"
NOTA_CERRADO = "Con la corrección, el hallazgo ya no aparece en la lista de hallazgos"
NOTA_SIGUE = "Con la corrección, el hallazgo sigue abierto"
NOTA_CAMBIO_ID = ("Con la corrección, el hallazgo sigue abierto, ahora como «{tipo}», y queda "
                  "como un hallazgo nuevo en la lista")


class ConsultaFueraDeOrden(ValueError):
    """El paso no corresponde al estado de la consulta (p. ej. respuesta sin envío)."""


class CorreccionInvalida(ValueError):
    """La cifra corregida no aplica a ese tipo de hallazgo."""


class ResumenLLM(BaseModel):
    resumen: str = Field(description="La respuesta del oferente en una sola línea, sin inventar")
    propone_resuelto: bool = Field(description="Si la respuesta aclara el hallazgo")
    motivo: str = Field(description="Por qué, en una frase")


def ahora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# --- lectura -------------------------------------------------------------------------------

def registros(repo: Repositorio, licitacion_id: str) -> tuple[Mapping[str, Any], ...]:
    try:
        return repo.consultas_oferente(licitacion_id)
    except Exception:
        logger.warning("No se pudieron leer las consultas al oferente", exc_info=True)
        return ()


def _registro(repo: Repositorio, licitacion_id: str, hallazgo_id: str) -> Json | None:
    return next((dict(r) for r in repo.consultas_oferente(licitacion_id)
                 if r["hallazgo_id"] == hallazgo_id), None)


def correcciones(regs: Sequence[Mapping[str, Any]]) -> tuple[Correccion, ...]:
    """La última corrección numérica de cada consulta respondida, en orden de creación."""
    salida = []
    for r in regs:
        corr = next((x["correccion"] for x in reversed(r.get("respuestas") or [])
                     if x.get("correccion")), None)
        if corr is None:
            continue
        salida.append(Correccion(
            hallazgo_id=r["hallazgo_id"], tipo=r["tipo"], oferente=r["oferente"],
            codigo=r.get("codigo"), origen=Origen.model_validate(r["origen"]),
            cantidad=(corr.get("cantidad") or {}).get("corregida"),
            precio=(corr.get("precio") or {}).get("corregida"), fuente=corr["fuente"]))
    return tuple(salida)


def vista(r: Mapping[str, Any], vigentes: set[str] | None = None) -> Json:
    """Lo que devuelve la API por consulta: el registro y su estado, con lo último a mano."""
    envio = r.get("envio") or {}
    borrador = r.get("borrador") or {}
    respuestas = list(r.get("respuestas") or [])
    extra = {} if vigentes is None else {"hallazgo_vigente": r["hallazgo_id"] in vigentes}
    return {**dict(r), "asunto": envio.get("asunto") or borrador.get("asunto"),
            "cuerpo": envio.get("cuerpo") or borrador.get("cuerpo"),
            "enviada_en": envio.get("enviada_en"), "canal": envio.get("canal"),
            "ultima_respuesta": respuestas[-1] if respuestas else None, **extra}


def listar(servicio: Any, licitacion_id: str) -> list[Json]:
    vigentes = {h["id"] for h in servicio.hallazgos(licitacion_id)}
    return [vista(r, vigentes) for r in registros(servicio.repo, licitacion_id)]


def estados(repo: Repositorio, licitacion_id: str) -> dict[str, Mapping[str, Any]]:
    """Consulta por hallazgo (para el cuadro Excel)."""
    return {r["hallazgo_id"]: r for r in registros(repo, licitacion_id)}


# --- escritura -----------------------------------------------------------------------------

def _hallazgo(servicio: Any, licitacion_id: str, hallazgo_id: str) -> Json:
    from nextbrick_estudio.servicio import NoEncontrado  # evita el ciclo de imports
    h = next((x for x in servicio.hallazgos(licitacion_id) if x["id"] == hallazgo_id), None)
    if h is None:
        raise NoEncontrado(f"No existe el hallazgo {hallazgo_id} en {licitacion_id}")
    cifras(h)  # lanza SinConsulta si el tipo no amerita consulta
    return h


def _nuevo(licitacion_id: str, h: Json, fecha: str) -> Json:
    return {"licitacion_id": licitacion_id, "hallazgo_id": h["id"], "oferente": h["oferente"],
            "tipo": h["tipo"], "codigo": h.get("codigo"), "partida_nombre": h.get("partida_nombre"),
            "unidad": h.get("unidad"), "origen": h.get("fuente") or {"archivo": ""},
            "valor_original": h.get("valor"), "pu_original": h.get("pu_ofertado"),
            "estado": "borrador", "borrador": None, "envio": None, "respuestas": [],
            "creado_en": fecha, "actualizado_en": fecha}


def registrar_borrador(servicio: Any, licitacion_id: str, borrador: Mapping[str, Any]) -> None:
    """Anota que hay un borrador. No falla nunca: el borrador ya se entregó."""
    try:
        hid = borrador["hallazgo_id"]
        previo = _registro(servicio.repo, licitacion_id, hid)
        if previo is not None and previo["estado"] != "borrador":
            return
        fecha = ahora()
        base = previo or _nuevo(licitacion_id, _hallazgo(servicio, licitacion_id, hid), fecha)
        servicio.repo.guardar_consulta_oferente(licitacion_id, hid, {
            **base, "actualizado_en": fecha,
            "borrador": {"asunto": borrador["asunto"], "cuerpo": borrador["cuerpo"],
                         "generado_por": borrador.get("generado_por"), "creado_en": fecha}})
    except Exception:
        logger.warning("No se pudo registrar el borrador de consulta", exc_info=True)


def marcar_enviada(servicio: Any, licitacion_id: str, hallazgo_id: str,
                   asunto: str | None, cuerpo: str | None) -> Json:
    servicio.resultado(licitacion_id)  # 404 si no existe la licitación
    previo = _registro(servicio.repo, licitacion_id, hallazgo_id)
    if previo is not None and previo["estado"] == "respondida":
        raise ConsultaFueraDeOrden("La consulta ya tiene respuesta del oferente: no se reenvía")
    fecha = ahora()
    base = previo or _nuevo(licitacion_id, _hallazgo(servicio, licitacion_id, hallazgo_id), fecha)
    borrador = base.get("borrador") or {}
    asunto_final = asunto or borrador.get("asunto")
    cuerpo_final = cuerpo or borrador.get("cuerpo")
    if not asunto_final or not cuerpo_final:
        raise CorreccionInvalida("Falta el asunto o el cuerpo: pide primero el borrador o envíalos")
    nuevo = {**base, "estado": "enviada", "actualizado_en": fecha,
             "envio": {"asunto": asunto_final, "cuerpo": cuerpo_final, "enviada_en": fecha,
                       "canal": CANAL}}
    servicio.repo.guardar_consulta_oferente(licitacion_id, hallazgo_id, nuevo)
    return vista(nuevo)


def _validar(tipo: str, cantidad: float | None, precio: float | None) -> None:
    if cantidad is None and precio is None:
        return
    if tipo == "omision" and (cantidad is None or precio is None):
        raise CorreccionInvalida("Para una partida omitida se necesitan cantidad y precio "
                                 "corregidos")
    if tipo == "global_sin_desglose" and cantidad is None:
        raise CorreccionInvalida("Para desglosar un global se necesita la cantidad corregida")


def _correccion(r: Json, cantidad: float | None, precio: float | None, fecha: str) -> Json | None:
    if cantidad is None and precio is None:
        return None
    previa = next((x["correccion"] for x in reversed(r["respuestas"]) if x.get("correccion")), {})
    cant_ant = (previa.get("cantidad") or {}).get("corregida", r.get("valor_original"))
    pu_ant = (previa.get("precio") or {}).get("corregida", r.get("pu_original"))
    return {"fuente": f"respuesta del oferente, {fecha[:10]}",
            "cantidad": {"original": r.get("valor_original"), "anterior": cant_ant,
                         "corregida": cantidad} if cantidad is not None else None,
            "precio": {"original": r.get("pu_original"), "anterior": pu_ant,
                       "corregida": precio} if precio is not None else None}


def _primeras_lineas(texto: str) -> str:
    lineas = [l.strip() for l in texto.splitlines() if l.strip()]
    return " ".join(lineas[:LINEAS_RESUMEN])[:MAX_RESUMEN]


def _instruccion(r: Json, texto: str) -> str:
    datos = {"tipo_hallazgo": r["tipo"], "partida": r.get("partida_nombre") or r.get("codigo"),
             "oferente": r["oferente"], "consulta_enviada": (r.get("envio") or {}).get("cuerpo"),
             "respuesta_del_oferente": texto}
    return ("Eres analista de estudio de propuestas de una constructora en Chile. Resume en una "
            "sola línea la respuesta del oferente a nuestra consulta, sin agregar datos, y propone "
            "si con ella el hallazgo queda resuelto (la decisión final es de una persona).\n\n"
            + datos_terceros.bloque(datos))


def resumir(r: Json, texto: str, llm: ClienteLLM | None) -> Json:
    """Resumen del modelo o, sin modelo o si falla, las primeras líneas (`resumen_por: "texto"`,
    con `aviso_modelo` si el modelo falló)."""
    respuesta = (pedir_estructurado(datos_terceros.SISTEMA, _instruccion(r, texto), ResumenLLM,
                                    cliente=llm, max_tokens=MAX_TOKENS)
                 if llm is not None else None)
    salida = respuesta.salida if respuesta is not None else None
    if not isinstance(salida, ResumenLLM):
        aviso = respuesta.aviso_modelo if respuesta is not None else None
        if aviso:
            logger.warning("El modelo no resumió la respuesta del oferente (%s)", aviso)
        return {"resumen": _primeras_lineas(texto), "resumen_por": "texto",
                "propone_resuelto": None, "motivo_propuesta": None, "aviso_modelo": aviso}
    return {"resumen": " ".join(salida.resumen.split())[:MAX_RESUMEN], "resumen_por": "modelo",
            "propone_resuelto": salida.propone_resuelto,
            "motivo_propuesta": " ".join(salida.motivo.split())[:MAX_RESUMEN],
            "aviso_modelo": None}


def _ranking_corto(servicio: Any, licitacion_id: str, criterio: str) -> list[Json]:
    rk = servicio.ranking(licitacion_id, criterio)
    return [{k: o[k] for k in ("oferente", "posicion", "puntaje", "ofertado", "ajustado")}
            for o in rk["oferentes"]]


def _validar_criterio(servicio: Any, criterio: str) -> None:
    if criterio not in servicio.presets():
        raise PresetDesconocido(criterio)


def _sucesor(previo: Json, ids_antes: set[str], hallazgos: Sequence[Json]) -> Json | None:
    """El hallazgo que quedó sobre la misma partida y oferente con otro id (p. ej. la cantidad
    corregida pasó de baja a alta) y que no estaba en `ids_antes`."""
    if not previo.get("codigo"):
        return None
    return next((h for h in hallazgos if h["id"] not in ids_antes
                 and h.get("oferente") == previo["oferente"]
                 and h.get("codigo") == previo["codigo"]), None)


def _nota(correccion: Json | None, despues: Json | None, cambio_id: bool) -> str | None:
    if correccion is None:
        return None
    if despues is None:
        return NOTA_CERRADO
    if cambio_id:
        return NOTA_CAMBIO_ID.format(tipo=tipo_hallazgo(despues["tipo"]))
    return NOTA_SIGUE


def registrar_respuesta(servicio: Any, licitacion_id: str, hallazgo_id: str, texto: str,
                        cantidad: float | None, precio: float | None, adjunta_partida: bool,
                        llm: Callable[[], ClienteLLM | None],
                        criterio: str = PRESET_RANKING) -> Json:
    servicio.resultado(licitacion_id)  # 404 si no existe la licitación
    _validar_criterio(servicio, criterio)
    previo = _registro(servicio.repo, licitacion_id, hallazgo_id)
    if previo is None or previo["estado"] == "borrador":
        raise ConsultaFueraDeOrden("Primero marca la consulta como enviada")
    _validar(previo["tipo"], cantidad, precio)
    fecha = ahora()
    correccion = _correccion(previo, cantidad, precio, fecha)
    antes = _ranking_corto(servicio, licitacion_id, criterio) if correccion else None
    hallazgos_antes = servicio.hallazgos(licitacion_id)
    h_antes = next((h for h in hallazgos_antes if h["id"] == hallazgo_id), None)
    respuesta = {"texto": texto, "recibida_en": fecha, "adjunta_partida": adjunta_partida,
                 "correccion": correccion, **resumir(previo, texto, llm())}
    nuevo = {**previo, "estado": "respondida", "actualizado_en": fecha,
             "respuestas": [*previo["respuestas"], respuesta]}
    servicio.repo.guardar_consulta_oferente(licitacion_id, hallazgo_id, nuevo)
    hallazgos_despues = servicio.hallazgos(licitacion_id)
    mismo = next((h for h in hallazgos_despues if h["id"] == hallazgo_id), None)
    # Si el id ya había cambiado en una respuesta anterior, el sucesor existía desde antes.
    previos = {h["id"] for h in hallazgos_antes} if h_antes is not None else set()
    sucesor = None if mismo else _sucesor(previo, previos, hallazgos_despues)
    h_despues = mismo or sucesor
    return {"consulta": vista(nuevo), "hallazgo_antes": h_antes, "hallazgo_despues": h_despues,
            "hallazgo_cambio_id": sucesor is not None,
            "id_nuevo": sucesor["id"] if sucesor else None,
            "cerrado": h_despues is None,
            "nota": _nota(correccion, h_despues, sucesor is not None),
            "ranking": {"preset": criterio, "criterio": criterio, "antes": antes,
                        "despues": _ranking_corto(servicio, licitacion_id, criterio)}
            if correccion else None}


__all__ = ["ConsultaFueraDeOrden", "CorreccionInvalida", "SinConsulta", "correcciones",
           "estados", "listar", "marcar_enviada", "registrar_borrador", "registrar_respuesta"]
