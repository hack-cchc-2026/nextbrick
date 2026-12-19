"""La memoria vigente de la empresa: histórico de demo más (o en vez de) lo que ella cargó.

`recursos_con_cargado` devuelve los mismos `Recursos` si no hay nada cargado (la demo queda
idéntica) o una copia nueva con los precios y fichas sumados o reemplazados.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

from nextbrick_estudio.historico_almacen import Modos, PrecioCargado, ProveedorCargado
from nextbrick_estudio.modelos import Contrato, RegistroPrecio
from nextbrick_estudio.numeros import normalizar_texto
from nextbrick_estudio.pipeline import Recursos

FUENTE_PRECIO = "Histórico cargado por la empresa"
FUENTE_PROVEEDOR = "Histórico de proveedores cargado por la empresa"
NOTA_UF_APROXIMADA = "convertido a UF con la UF del día (aproximado)"


def registro(p: PrecioCargado) -> RegistroPrecio:
    detalle = f" ({p.archivo})" if p.archivo else ""
    nota = f" · {NOTA_UF_APROXIMADA}" if p.uf_aproximada else ""
    return RegistroPrecio(codigo=p.codigo, region=p.region, fecha=p.fecha, precio_uf=p.precio_uf,
                          unidad=p.unidad, obra=p.obra, fuente=f"{FUENTE_PRECIO}{detalle}{nota}",
                          ficticio=False)


def fusionar_contratos(previos: Sequence[Contrato],
                       nuevos: Sequence[Contrato]) -> tuple[Contrato, ...]:
    """Un contrato con el mismo nombre de obra se reemplaza por el más nuevo."""
    claves = {normalizar_texto(c.obra) for c in nuevos}
    return (*(c for c in previos if normalizar_texto(c.obra) not in claves), *nuevos)


def fusionar_proveedor(previo: ProveedorCargado | None,
                       nuevo: ProveedorCargado) -> ProveedorCargado:
    """Lo cargado antes para ese RUT más lo nuevo (el PPC nuevo, si viene, manda)."""
    if previo is None:
        return nuevo
    return nuevo.model_copy(update={
        "nombre": nuevo.nombre or previo.nombre,
        "ppc": nuevo.ppc if nuevo.ppc is not None else previo.ppc,
        "semanas": nuevo.semanas if nuevo.ppc is not None else previo.semanas,
        "contratos": fusionar_contratos(previo.contratos, nuevo.contratos),
    })


def _fuente(p: ProveedorCargado) -> dict[str, Any]:
    detalle = f" ({p.archivo})" if p.archivo else ""
    return {"texto": f"{FUENTE_PROVEEDOR}{detalle}", "url": None}


def registro_proveedor(demo: Mapping[str, Any] | None, p: ProveedorCargado) -> dict[str, Any]:
    """La ficha (formato de `proveedores.json`) con lo cargado encima de la de demo."""
    base = dict(demo or {})
    contratos = fusionar_contratos(
        tuple(Contrato.model_validate(c) for c in base.get("contratos", [])), p.contratos)
    aporta = bool(p.contratos) or p.ppc is not None
    reg = {**base, "nombre": p.nombre or base.get("nombre"),
           "ficticio": bool(base.get("ficticio", False)) and not aporta,
           "origen_dato": _origen_ficha(bool(base), aporta),
           "contratos": [c.model_dump() for c in contratos]}
    if p.contratos:
        reg = {**reg, "fuente_contratos": _fuente(p)}
    if p.ppc is not None:
        reg = {**reg, "ppc": {"valor": p.ppc, "semanas": p.semanas, "fuente": _fuente(p)},
               "cnc": base.get("cnc", [])}
    return reg


def _origen_ficha(hay_demo: bool, aporta: bool) -> str:
    """La ficha cuenta como cargada apenas lo cargado (o un cierre) le aporta contratos o PPC."""
    if not aporta:
        return "demo" if hay_demo else "cargado"
    return "mixto" if hay_demo else "cargado"


def recursos_con_cargado(recursos: Recursos, precios: Sequence[PrecioCargado],
                         proveedores: Sequence[ProveedorCargado], modos: Modos) -> Recursos:
    sin_cambios = (not precios and not proveedores and modos.precios == "sumar"
                   and modos.proveedores == "sumar")
    if sin_cambios:
        return recursos
    demo_precios = recursos.historicos if modos.precios == "sumar" else ()
    demo_prov = recursos.proveedores if modos.proveedores == "sumar" else {}
    cargados = {p.rut: registro_proveedor(demo_prov.get(p.rut), p) for p in proveedores}
    return recursos.model_copy(update={
        "historicos": (*demo_precios, *(registro(p) for p in precios)),
        "proveedores": {**demo_prov, **cargados},
    })


def conteo(historicos: Sequence[RegistroPrecio]) -> Counter[tuple[str, str]]:
    return Counter((r.codigo, r.region) for r in historicos)


def nuevos_cubiertos(antes: Sequence[RegistroPrecio], despues: Sequence[RegistroPrecio],
                     min_registros: int, nombres: Mapping[str, str]) -> list[dict[str, Any]]:
    """(código, región) que antes no alcanzaban `min_registros` y ahora sí."""
    previo, actual = conteo(antes), conteo(despues)
    return [{"codigo": c, "region": r, "partida_nombre": nombres.get(c), "registros": n}
            for (c, r), n in sorted(actual.items())
            if n >= min_registros and previo.get((c, r), 0) < min_registros]


def _origen_dato(demo: int, propios: int) -> str:
    """De dónde vienen los datos, como en los hallazgos (#83): demo, cargado o mixto."""
    if propios and demo:
        return "mixto"
    return "cargado" if propios else "demo"


ORIGEN_LISTA = {"demo": "demo", "cargado": "cargado", "mixto": "demo+cargado"}


def _fila_precios(recursos_demo: Recursos, clave: tuple[str, str], demo: int, cargados: int,
                  de_cierres: int, minimo: int) -> dict[str, Any]:
    """`cargados` cuenta todo lo de la empresa (a mano y de cierres); `de_cierres`, solo lo de
    cierres de contrato."""
    codigo, region = clave
    propios = cargados + de_cierres
    return {"codigo": codigo, "region": region, "partida_nombre": _nombre(recursos_demo, codigo),
            "demo": demo, "cargados": propios, "de_cierres": de_cierres,
            "total": demo + propios, "suficiente": demo + propios >= minimo,
            "origen_dato": _origen_dato(demo, propios)}


def _fila_proveedor(rut: str, reg: Mapping[str, Any]) -> dict[str, Any]:
    """El origen sale de la ficha vigente (`origen_dato`): así cuenta también lo que sumó un
    cierre de contrato. `origen` lo dice con los textos de siempre (demo+cargado = mixto)."""
    origen_dato = str(reg.get("origen_dato") or "demo")
    return {"rut": rut, "nombre": reg.get("nombre"), "contratos": len(reg.get("contratos", [])),
            "ppc": (reg.get("ppc") or {}).get("valor"),
            "origen": ORIGEN_LISTA.get(origen_dato, origen_dato), "origen_dato": origen_dato}


def resumen(recursos_demo: Recursos, vigentes: Recursos, precios: Sequence[PrecioCargado],
            proveedores: Sequence[ProveedorCargado], modos: Modos,
            persistencia: str, de_cierres: Sequence[PrecioCargado] = ()) -> dict[str, Any]:
    """Lo que hay hoy en la memoria de la empresa, separando demo de lo cargado a mano y de lo
    que sumaron los cierres de contrato (`de_cierres`)."""
    minimo = recursos_demo.config.min_registros_historia
    demo = conteo(recursos_demo.historicos) if modos.precios == "sumar" else Counter()
    cargado = conteo(tuple(registro(p) for p in precios))
    cierres = conteo(tuple(registro(p) for p in de_cierres))
    por_codigo = [
        _fila_precios(recursos_demo, k, demo.get(k, 0), cargado.get(k, 0), cierres.get(k, 0),
                      minimo)
        for k in sorted(set(demo) | set(cargado) | set(cierres))
    ]
    return {
        "persistencia": persistencia,
        "min_registros_historia": minimo,
        "precios": {"modo": modos.precios, "demo": sum(demo.values()),
                    "cargados": len(precios), "de_cierres": len(de_cierres),
                    "vigentes": len(vigentes.historicos),
                    "uf_aproximada": any(p.uf_aproximada for p in (*precios, *de_cierres)),
                    "por_codigo_region": por_codigo},
        "proveedores": {"modo": modos.proveedores,
                        "demo": len(recursos_demo.proveedores) if modos.proveedores == "sumar"
                        else 0,
                        "cargados": len(proveedores),
                        "lista": [_fila_proveedor(rut, reg)
                                  for rut, reg in sorted(vigentes.proveedores.items())]},
    }


def _nombre(recursos: Recursos, codigo: str) -> str | None:
    partida = recursos.catalogo.get(codigo)
    return partida.nombre if partida else None
