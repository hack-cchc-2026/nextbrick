"""Forma de las respuestas JSON: el contrato de `web/js/api.js` y `web/mock/*.json`.

Donde el mock y el modelo interno difieren, manda el mock (p. ej. `fuente` es el origen
{archivo, hoja, fila}; las citas {texto, url} van en `fuentes`; unidades en mayúscula: ML, UN).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from nextbrick_estudio import pasos_flujo
from nextbrick_estudio.complementos import con_complementos
from nextbrick_estudio.modelos import Alerta, FichaProveedor, Fuente, PrecioUF, Resultado
from nextbrick_estudio.normalizacion import json_normalizacion
from nextbrick_estudio.ponderar import Ranking
from nextbrick_estudio.proveedores import adjudicaciones, texto_readjudicaciones
from nextbrick_estudio.repositorio import Adjudicacion
from nextbrick_estudio.textos import plural

PASOS = pasos_flujo.PASOS
MARGEN_PPC = 10  # un PPC bajo la referencia por más de esto vuelve la ficha un hallazgo
UNIDAD_FRONT = {"m": "ML", "m2": "M2", "m3": "M3", "un": "UN", "kg": "KG", "gl": "GL"}
Json = dict[str, Any]


def num(valor: float | None) -> float | int | None:
    if valor is None:
        return None
    return int(valor) if float(valor).is_integer() else round(valor, 2)


def unidad(u: str | None) -> str | None:
    return UNIDAD_FRONT.get(u, u.upper() if u else None)


# Fichas guardadas antes: la marca iba en cada fuente y el nombre del método en inglés.
_MARCAS_VIEJAS = ((" · dato sintético", ""),
                  ("Reuniones semanales de obra (Last Planner System)",
                   "Reuniones semanales de planificación de obra"),
                  (" (Last Planner System)", ""))
NOTA_SINTETICA = "Datos sintéticos de la demostración: no son de ninguna empresa real"


def _sin_marca(f: Fuente) -> Fuente:
    texto = f.texto
    for vieja, nueva in _MARCAS_VIEJAS:
        texto = texto.replace(vieja, nueva)
    return f if texto == f.texto else f.model_copy(update={"texto": texto})


def _fuentes_ficha(f: FichaProveedor) -> list[Json]:
    """Las fuentes de la ficha sin repetir en cada una que es dato sintético: se dice una vez, al
    final, si la ficha sale de la demostración."""
    citas = [_sin_marca(x) for x in ([f.fuente_contratos] if f.fuente_contratos else [])
             + [i.fuente for i in f.indicadores if i.fuente]]
    nota = [Fuente(texto=NOTA_SINTETICA)] if f.ficticio and not f.sin_historia else []
    return _fuentes([*citas, *nota])


def _fuentes(fuentes: Sequence[Fuente]) -> list[Json]:
    """Sin repetidas (varios indicadores citan la misma fuente), en el orden en que aparecen."""
    unicas = dict.fromkeys((f.texto, f.url) for f in fuentes)
    return [{"texto": t, "url": u} for t, u in unicas]


def _cortos(r: Resultado) -> dict[str, str]:
    return {c.oferente: c.recepcion.corto for c in r.cotizaciones}


def hallazgo_alerta(a: Alerta, r: Resultado, estado: str) -> Json:
    cortos = _cortos(r)
    base: Json = {
        "id": a.id, "paso": a.paso, "tipo": a.tipo.value, "codigo": a.codigo,
        "oferente": a.oferente, "oferente_corto": cortos.get(a.oferente, a.oferente),
        "partida_nombre": r.nombres_partidas.get(a.codigo) if a.codigo else None,
        "valor": num(a.valor), "referencia": num(a.referencia), "delta_pct": a.delta_pct,
        "unidad": unidad(a.unidad), "fuente": a.origen.model_dump(), "estado": estado,
        "fuentes": _fuentes(a.fuentes), "pilar": a.pilar,
    }
    extras: Json = {
        "comparacion": [{"oferente": c.oferente, "oferente_corto": cortos.get(c.oferente, c.oferente),
                         "cantidad": num(c.cantidad), "omitio": c.omitio} for c in a.comparacion]
        if a.comparacion is not None else None,
        "diferencia_clp": num(a.diferencia_clp), "pu_ofertado": num(a.pu_ofertado),
        "pu_historico_mediana": num(a.pu_historico_mediana),
        "pu_mediana_oferentes": num(a.pu_mediana_oferentes),
        "contratos_referencia": list(a.contratos_referencia) if a.contratos_referencia else None,
        "texto_original": a.texto_original, "confianza": a.confianza,
        "origen_dato": a.origen_dato,
        "motivo": a.motivo,
        "moneda_iva": json_normalizacion(a.normalizacion) if a.normalizacion else None,
    }
    return {**base, **{k: v for k, v in extras.items() if v is not None}}


def ficha_destaca(f: FichaProveedor, ppc_referencia: float) -> bool:
    """La ficha se vuelve hallazgo cuando el historial cambia la lectura de la oferta."""
    con_problemas = any(c.aumento_pct > 0 or c.atraso_dias > 0 or c.readjudicada
                        for c in f.contratos)
    return con_problemas or (f.ppc is not None and f.ppc < ppc_referencia - MARGEN_PPC)


def hallazgo_ficha(f: FichaProveedor, id_: str, estado: str) -> Json:
    return {
        "id": id_, "paso": "05", "tipo": "ficha_proveedor", "codigo": None,
        "oferente": f.oferente, "oferente_corto": f.corto, "partida_nombre": None,
        "valor": sum(1 for c in f.contratos if c.aumento_pct > 0),
        "referencia": len(f.contratos), "delta_pct": None, "unidad": "contratos",
        "fuente": {"archivo": "cierres de contrato", "hoja": None, "fila": None},
        "estado": estado, "rut": f.rut, "ficticio": f.ficticio, "origen_dato": f.origen_dato,
        # Solo los ejecutados (con aumento y atraso conocidos); las adjudicaciones de datos
        # públicos van aparte, para no leerlas como «cumplió sin aumentos ni atrasos».
        "contratos": [{"obra": c.obra, "aumento_pct": num(c.aumento_pct), "atraso_dias": c.atraso_dias,
                       "partidas_con_aumento": list(c.partidas_con_aumento)}
                      for c in f.contratos if c.ejecutado],
        "adjudicaciones": [{"obra": c.obra, "readjudicada": c.readjudicada}
                           for c in adjudicaciones(f.contratos)],
        "readjudicadas": sum(1 for c in f.contratos if c.readjudicada),
        "resumen_readjudicaciones": texto_readjudicaciones(f.contratos),
        "ppc": num(f.ppc), "semanas_registradas": f.semanas_registradas,
        "cnc": [f"{c.causa} ({plural(c.semanas, 'semana')})" for c in f.cnc],
        "cnc_detalle": [c.model_dump() for c in f.cnc],
        "indicadores": [i.model_dump() for i in f.indicadores],
        "fuentes": _fuentes_ficha(f),
        "pilar": "cadena_de_valor",
    }


def resumen_licitacion(r: Resultado, adjudicacion: Adjudicacion | None) -> Json:
    """Fila del listado `GET /licitaciones`."""
    l = r.licitacion
    return {"id": l.id, "nombre": l.nombre, "obra": l.obra, "region": l.region,
            "comuna": l.comuna, "ficticio": l.ficticio, "n_cotizaciones": len(r.cotizaciones),
            "adjudicada": adjudicacion is not None}


def licitacion(r: Resultado, adjudicacion: Adjudicacion | None,
               flujo: Json | None = None) -> Json:
    """`flujo` es `pasos_flujo.calcular(...)` con los datos de la licitación (hallazgos,
    consultas, ciclo, cierre). Sin él, los pasos salen solo de cotizaciones y adjudicación."""
    l = r.licitacion
    flujo = flujo or pasos_flujo.calcular(
        len(r.cotizaciones), (), (), {}, (), adjudicacion.oferente if adjudicacion else None,
        None)
    return {
        "id": l.id, "nombre": l.nombre, "obra": l.obra, "n_cotizaciones": len(r.cotizaciones),
        "pasos": flujo["pasos"], "pasos_detalle": flujo["pasos_detalle"],
        "region": l.region, "comuna": l.comuna,
        "ficticio": l.ficticio, "uf_del_dia": uf_del_dia(r),
        "cotizaciones": [{
            "oferente": c.oferente, "oferente_corto": c.recepcion.corto, "rut": c.recepcion.rut,
            "archivo": c.recepcion.archivo, "recibido_en": c.recepcion.recibido_en,
            "hash": c.recepcion.hash, "n_lineas": len(c.lineas),
            "lineas_dudosas": sum(1 for x in c.lineas if x.dudosa),
            "neto_ofertado": num(c.neto_ofertado), "total_declarado": num(c.total_declarado),
            "avisos_lectura": list(c.avisos_lectura),
            **json_normalizacion(c.normalizacion),
        } for c in r.cotizaciones],
        "adjudicacion": adjudicacion.model_dump() if adjudicacion else None,
    }


def uf_del_dia(r: Resultado) -> Json:
    return {"fecha": r.uf.fecha, "valor_clp": r.uf.valor_clp, "fuente": r.uf.fuente.model_dump(),
            "ficticio": r.uf.ficticio}


def ranking(rk: Ranking, nota_pilares: str) -> Json:
    return {
        "preset": rk.preset, "pesos": {k: num(v) for k, v in rk.pesos.items()},
        "pilares": {k: num(v) for k, v in rk.pilares.items()}, "nota_pilares": nota_pilares,
        "oferentes": [{
            "oferente": f.oferente, "oferente_corto": f.corto, "ofertado": num(f.ofertado),
            "ajustado": num(f.ajustado), "puntaje": f.puntaje,
            "posicion_por_precio": f.posicion_por_precio, "posicion_ajustado": f.posicion_ajustado,
            "posicion": f.posicion, "historial": f.historial, "sin_historia": f.sin_historia,
            "por_criterio": f.por_criterio, "por_pilar": f.por_pilar,
            "criterios_sin_dato": dict(f.criterios_sin_dato),
        } for f in rk.filas],
        "sin_datos": [s.model_dump() for s in rk.sin_datos],
        "criterios_sin_dato": dict(rk.criterios_sin_dato),
    }


ORIGEN_LICITACION, ORIGEN_COMPLEMENTO = "licitacion", "complemento"


def contexto_cad(r: Resultado, pesos_pilares: Mapping[str, float],
                 complementos: Sequence[PrecioUF] = (),
                 adjudicacion: Json | None = None) -> Json:
    """Contrato con la extensión de Vicente (pasos 07–10).

    `precios_uf` trae los precios del itemizado (región de la licitación) y los de las partidas
    de complementación de CAD (regiones de sus lotes). Cada precio dice si es `ficticio` y de
    dónde sale en `origen`: "licitacion" (partida del itemizado) o "complemento" (tabla de
    complementos; solo entra si la licitación no tiene ya ese código en esa región).
    `licitacion.especialidad` es el texto libre de la licitación (None si no se informó).
    `adjudicacion.criterio` es el preset con que se adjudicó (None si la adjudicación es
    anterior a guardarlo); `adjudicacion.preset` repite el pedido en el query (compatibilidad).
    """
    l = r.licitacion
    propios = tuple(r.precios_uf)
    extra = con_complementos(propios, complementos)[len(propios):]
    return {
        "licitacion": {"id": l.id, "nombre": l.nombre, "region": l.region, "comuna": l.comuna,
                       "especialidad": l.especialidad},
        "proyecto_tipo": None, "uf_del_dia": uf_del_dia(r),
        "precios_uf": ([{**p.model_dump(), "origen": ORIGEN_LICITACION} for p in propios]
                       + [{**p.model_dump(), "origen": ORIGEN_COMPLEMENTO} for p in extra]),
        "pesos_mandante": {k: num(v) for k, v in pesos_pilares.items()},
        "adjudicacion": adjudicacion,
    }
