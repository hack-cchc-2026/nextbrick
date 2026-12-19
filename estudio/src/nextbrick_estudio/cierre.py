"""Paso 11 · Cierre de contrato: lo que pasó de verdad en la obra vuelve a la memoria.

Al cerrar una licitación adjudicada:
1. la ficha del proveedor suma un contrato (aumento de obra %, atraso y PPC si viene);
2. el histórico de precios suma los P.U. de las partidas de su cotización (ajustados si hubo
   aumentos por partida), en UF de la fecha de término, con origen `cierre:{licitacion_id}`;
3. queda un evento `cerrar_contrato` en la auditoría.

Son números: todo lo hace código, sin modelo. `reiniciar` deshace 1 y 2 (ver `cierre_almacen`).
"""

from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from datetime import date
from typing import Any

from nextbrick_estudio import auditoria, respuestas
from nextbrick_estudio.cierre_almacen import AumentoCierre, Cierre, UFCierre, origen_de
from nextbrick_estudio.config import ConfigUF
from nextbrick_estudio.historico_almacen import PrecioCargado
from nextbrick_estudio.modelos import Contrato, Cotizacion, FichaProveedor, ValorUF
from nextbrick_estudio.repositorio import ahora_iso
from nextbrick_estudio.servicio import NoEncontrado, Servicio
from nextbrick_estudio.uf import _desde_mindicador, _leer_url, hoy_en_chile

logger = logging.getLogger("nextbrick.estudio.cierre")

Json = dict[str, Any]
UFHistorica = Callable[[str], ValorUF | None]
TOLERANCIA_AUMENTOS = 0.01  # 1 %: si los aumentos no explican la diferencia, se avisa


class SinAdjudicar(Exception):
    """La licitación no está adjudicada: no hay contrato que cerrar (409)."""


class CierreInvalido(ValueError):
    """Los datos del cierre no cuadran con el contrato (400)."""


class CierreNoGuardado(RuntimeError):
    """La base de datos no aceptó el cierre (503)."""


# --- UF de la fecha de término -----------------------------------------------------------

_cache_uf: dict[str, ValorUF] = {}


def uf_mindicador(config: ConfigUF) -> UFHistorica:
    """UF de una fecha desde mindicador.cl (`/api/uf/dd-mm-aaaa`). None si no se pudo."""
    def buscar(fecha: str) -> ValorUF | None:
        if fecha in _cache_uf:
            return _cache_uf[fecha]
        dia = date.fromisoformat(fecha)
        url = f"{config.url.rstrip('/')}/{dia.strftime('%d-%m-%Y')}"
        try:
            uf = _desde_mindicador(_leer_url(url, config.timeout_s), url)
        except Exception as e:  # noqa: BLE001 - red, SSL o formato: se usa la UF del día
            logger.warning("UF histórica de %s no disponible: %s", fecha, type(e).__name__)
            return None
        if uf.fecha != fecha:
            return None
        _cache_uf[fecha] = uf
        return uf
    return buscar


def uf_para(fecha: str, uf_dia: ValorUF, historica: UFHistorica) -> UFCierre:
    if uf_dia.fecha == fecha and not uf_dia.ficticio:
        return UFCierre(valor_clp=uf_dia.valor_clp, fecha=fecha, aproximada=False)
    encontrada = historica(fecha)
    if encontrada is not None:
        return UFCierre(valor_clp=encontrada.valor_clp, fecha=fecha, aproximada=False)
    return UFCierre(valor_clp=uf_dia.valor_clp, fecha=uf_dia.fecha, aproximada=True)


# --- cálculo -------------------------------------------------------------------------------

def _cotizacion(servicio: Servicio, licitacion_id: str) -> Cotizacion:
    r = servicio.resultado(licitacion_id)  # NoEncontrado -> 404
    adj = servicio.repo.adjudicacion(licitacion_id)
    if adj is None:
        raise SinAdjudicar(f"{licitacion_id} no está adjudicada: adjudica antes de cerrar el "
                           "contrato.")
    cot = next((c for c in r.cotizaciones if c.oferente == adj.oferente), None)
    if cot is None:
        raise SinAdjudicar(f"{adj.oferente} ya no tiene cotización en {licitacion_id}: "
                           "vuelve a adjudicar.")
    return cot


def _partidas(cot: Cotizacion) -> dict[str, tuple[str | None, float, float]]:
    """Código -> (unidad, cantidad, total CLP) de las líneas comparables con P.U."""
    acumulado: dict[str, list[Any]] = {}
    for linea in cot.lineas:
        c = linea.cruda
        if not linea.comparable or not c.cantidad or c.pu is None or c.pu <= 0:
            continue
        previo = acumulado.get(linea.codigo, [linea.unidad or c.unidad, 0.0, 0.0])
        acumulado[linea.codigo] = [previo[0], previo[1] + c.cantidad,
                                   previo[2] + c.cantidad * c.pu]
    return {k: (v[0], v[1], v[2]) for k, v in acumulado.items()}


def _validar_aumentos(aumentos: Sequence[AumentoCierre], codigos: Sequence[str]) -> None:
    ajenos = sorted({a.partida_codigo for a in aumentos
                     if a.partida_codigo and a.partida_codigo not in codigos})
    if ajenos:
        raise CierreInvalido(f"Aumentos en partidas que no están en el contrato adjudicado: "
                             f"{', '.join(ajenos)}. Deja `partida_codigo` vacío si el aumento "
                             "no es de una partida.")


def precios_de(cot: Cotizacion, aumentos: Sequence[AumentoCierre], licitacion_id: str,
               obra: str, region: str, fecha: str, uf: UFCierre
               ) -> tuple[tuple[PrecioCargado, ...], list[Json]]:
    """P.U. de cada partida del contrato (con sus aumentos repartidos en la cantidad), en UF."""
    partidas = _partidas(cot)
    _validar_aumentos(aumentos, list(partidas))
    extra: dict[str, float] = defaultdict(float)
    for a in aumentos:
        if a.partida_codigo:
            extra[a.partida_codigo] += a.monto_clp
    precios, detalle = [], []
    for codigo, (unidad, cantidad, total) in sorted(partidas.items()):
        pu = total / cantidad
        pu_final = (total + extra.get(codigo, 0.0)) / cantidad
        precio = PrecioCargado(codigo=codigo, region=region, fecha=fecha,
                               precio_uf=round(pu_final / uf.valor_clp, 6), unidad=unidad or "",
                               obra=obra, rut_proveedor=cot.recepcion.rut,
                               uf_aproximada=uf.aproximada, archivo=origen_de(licitacion_id))
        precios.append(precio)
        detalle.append({"codigo": codigo, "unidad": unidad, "cantidad": round(cantidad, 4),
                        "pu_clp": round(pu, 2), "pu_final_clp": round(pu_final, 2),
                        "aumento_clp": round(extra.get(codigo, 0.0), 2),
                        "precio_uf": precio.precio_uf, "fecha": fecha,
                        "uf_aproximada": uf.aproximada, "origen": precio.archivo})
    return tuple(precios), detalle


def _avisos(adjudicado: float, final: float, aumentos: Sequence[AumentoCierre],
            uf: UFCierre, fecha: str) -> tuple[str, ...]:
    avisos = []
    diferencia, explicados = final - adjudicado, sum(a.monto_clp for a in aumentos)
    if aumentos and abs(diferencia - explicados) > TOLERANCIA_AUMENTOS * adjudicado:
        avisos.append(f"Los aumentos detallados suman {explicados:,.0f} CLP y la diferencia "
                      f"entre monto final y adjudicado es {diferencia:,.0f} CLP."
                      .replace(",", "."))
    if uf.aproximada:
        avisos.append(f"Sin UF del {fecha}: los precios se llevaron a UF con la del "
                      f"{uf.fecha} (aproximado).")
    return tuple(avisos)


def construir(servicio: Servicio, licitacion_id: str, datos: Mapping[str, Any], autor: str,
              historica: UFHistorica) -> tuple[Cierre, list[Json]]:
    cot = _cotizacion(servicio, licitacion_id)
    lic = servicio.resultado(licitacion_id).licitacion
    fecha = datos["fecha_termino"]
    if date.fromisoformat(fecha) > hoy_en_chile():
        raise CierreInvalido(f"La fecha de término ({fecha}) no puede ser futura.")
    adjudicado = cot.neto_ofertado
    if adjudicado <= 0:
        raise CierreInvalido("El contrato adjudicado no tiene monto: no se puede calcular el "
                             "aumento de obra.")
    final = float(datos["monto_final_clp"])
    aumentos = tuple(AumentoCierre.model_validate(a) for a in datos.get("aumentos") or ())
    uf = uf_para(fecha, servicio.uf, historica)
    obra = f"{lic.obra} · {lic.nombre}"
    precios, detalle = precios_de(cot, aumentos, licitacion_id, obra, lic.region, fecha, uf)
    pct = round((final - adjudicado) / adjudicado * 100, 2)
    contrato = Contrato(obra=obra, aumento_pct=pct, atraso_dias=int(datos["atraso_dias"]),
                        partidas_con_aumento=tuple(sorted({a.partida_codigo for a in aumentos
                                                           if a.partida_codigo})))
    cierre = Cierre(
        licitacion_id=licitacion_id, oferente=cot.oferente, rut=cot.recepcion.rut, obra=obra,
        region=lic.region, monto_adjudicado_clp=adjudicado, monto_final_clp=final,
        aumento_obra_pct=pct, fecha_termino=fecha, atraso_dias=contrato.atraso_dias,
        aumentos=aumentos, ppc=datos.get("ppc"), nota=datos.get("nota"), autor=autor,
        registrado_en=ahora_iso(), uf=uf, avisos=_avisos(adjudicado, final, aumentos, uf, fecha),
        contrato=contrato, precios=precios, precios_detalle=tuple(detalle))
    return cierre, detalle


# --- respuesta -----------------------------------------------------------------------------

def _ficha(servicio: Servicio, licitacion_id: str, oferente: str) -> Json | None:
    r = servicio.resultado(licitacion_id)
    f: FichaProveedor | None = next((x for x in r.fichas if x.oferente == oferente), None)
    if f is None:
        return None
    return {
        "rut": f.rut, "oferente": f.oferente, "sin_historia": f.sin_historia,
        "ppc": f.ppc, "destaca": respuestas.ficha_destaca(f, servicio.recursos.config
                                                          .ppc_referencia),
        "contratos": [c.model_dump() for c in f.contratos],
        "indicadores": [{"clave": i.clave, "pilar": i.pilar, "puntaje": i.puntaje,
                         "explicacion": i.explicacion} for i in f.indicadores],
    }


def json_cierre(c: Cierre, reemplazo: bool | None = None) -> Json:
    datos = c.model_dump(mode="json",
                         exclude={"precios", "contrato", "precios_detalle", "ficha_antes"})
    extra = {} if reemplazo is None else {"reemplaza_cierre_previo": reemplazo}
    return {**datos, "origen": c.origen, "contrato": c.contrato.model_dump(),
            "n_precios": len(c.precios), **extra}


def cerrar(servicio: Servicio, licitacion_id: str, datos: Mapping[str, Any], autor: str,
           historica: UFHistorica) -> Json:
    cierre, detalle = construir(servicio, licitacion_id, datos, autor, historica)
    antes = _ficha(servicio, licitacion_id, cierre.oferente)
    cierre = cierre.model_copy(update={"ficha_antes": antes})
    try:
        reemplazo = servicio.cierres.guardar(cierre)
    except Exception as e:
        logger.error("No se pudo guardar el cierre de %s", licitacion_id, exc_info=True)
        raise CierreNoGuardado("No se pudo guardar el cierre. Intenta de nuevo en un momento.") \
            from e
    despues = _ficha(servicio, licitacion_id, cierre.oferente)
    auditoria.registrar(
        servicio.repo, licitacion_id=licitacion_id, accion="cerrar_contrato",
        objetivo=cierre.oferente,
        antes={"contratos": len((antes or {}).get("contratos", [])),
               "reemplaza_cierre_previo": reemplazo},
        despues={"aumento_obra_pct": cierre.aumento_obra_pct,
                 "atraso_dias": cierre.atraso_dias, "precios_agregados": len(detalle),
                 "monto_final_clp": cierre.monto_final_clp},
        autor=autor)
    return {"cierre": json_cierre(cierre, reemplazo), "aumento_obra_pct": cierre.aumento_obra_pct,
            "ficha_antes": antes, "ficha_despues": despues, "precios_agregados": detalle}


def leer(servicio: Servicio, licitacion_id: str) -> Json:
    servicio.resultado_base(licitacion_id)  # 404 si no existe
    cierre = servicio.cierres.cierre(licitacion_id)
    if cierre is None:
        raise LookupError(f"{licitacion_id} aún no tiene cierre de contrato")
    return {"cierre": json_cierre(cierre), "aumento_obra_pct": cierre.aumento_obra_pct,
            "ficha_antes": cierre.ficha_antes,
            "ficha_despues": _ficha(servicio, licitacion_id, cierre.oferente),
            "precios_agregados": list(cierre.precios_detalle)}


def resumen_cierres(servicio: Servicio) -> Json:
    """Para `GET /historico`: lo que los cierres sumaron a la memoria."""
    cierres = servicio.cierres.cierres()
    return {"n": len(cierres), "precios": sum(len(c.precios) for c in cierres),
            "persistencia": servicio.cierres.persistencia,
            "lista": [{"licitacion_id": c.licitacion_id, "oferente": c.oferente, "rut": c.rut,
                       "aumento_obra_pct": c.aumento_obra_pct, "atraso_dias": c.atraso_dias,
                       "fecha_termino": c.fecha_termino, "precios": len(c.precios)}
                      for c in cierres]}


__all__ = ["CierreInvalido", "CierreNoGuardado", "NoEncontrado", "SinAdjudicar", "cerrar", "leer",
           "resumen_cierres", "uf_mindicador"]
