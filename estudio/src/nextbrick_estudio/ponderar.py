"""Paso 06 · Pondera con los criterios del mandante.

Los presets (`precio`, `equilibrado`, `cumplimiento`, `integral`) dan pesos a criterios
visibles; debajo, cada criterio se reparte en indicadores de los pilares CChC (ver
`config.json`). Gobernanza no se pondera (es la trazabilidad); comunidad queda fuera.

Productividad = 1 − penalización × (precio ajustado / el más bajo − 1), acotado a [0, 1]:
con penalización 3, cada 1 % sobre el ajustado más bajo resta 3 puntos. El resto sale de la
ficha (paso 05). Puntaje = Σ peso × puntaje, re-normalizado sobre los indicadores con dato.

El preset `integral` suma el criterio `condiciones` (condiciones comerciales y desvío contra el
presupuesto); sus indicadores llegan ya calculados en `extras` (ver `criterio_integral`). Un
preset que no los pondera no los ve: su puntaje y su orden no cambian.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from nextbrick_estudio.config import Config
from nextbrick_estudio.modelos import Cotizacion, FichaProveedor, Inmutable


class PresetDesconocido(ValueError):
    pass


class FilaRanking(Inmutable):
    oferente: str
    corto: str
    ofertado: float
    ajustado: float
    puntaje: int
    posicion_por_precio: int
    posicion_ajustado: int
    posicion: int
    historial: str
    sin_historia: bool
    por_criterio: dict[str, float | None]
    por_pilar: dict[str, float | None]
    # criterio sin dato para ESTE oferente (otros sí lo tienen) -> qué le faltó
    criterios_sin_dato: dict[str, str] = {}


RAZON_USD = ("Cotización en dólares (USD): Brickies no convierte dólares; pide la oferta en "
             "pesos o UF")


class SinDatos(Inmutable):
    """Oferente que no entra al ranking (p. ej. su archivo no se pudo leer) y por qué."""

    oferente: str
    corto: str
    razon: str


class Ranking(Inmutable):
    preset: str
    pesos: dict[str, float]
    pilares: dict[str, float]
    filas: tuple[FilaRanking, ...]
    sin_datos: tuple[SinDatos, ...] = ()
    # criterio con peso que ningún oferente pudo puntuar -> por qué (no se inventa el valor)
    criterios_sin_dato: dict[str, str] = {}


_POR_QUE_SIN_DATO = {
    "cumplimiento": "Ningún oferente tiene plan cumplido (PPC), contratos con aumentos de obra, "
                    "F30-1 ni adjudicaciones públicas con dato de readjudicación",
    "plazo": "Ningún oferente tiene contratos anteriores con días de atraso conocidos",
    "seguridad_y_residuos": "Ningún oferente tiene certificado de mutualidad y el itemizado no "
                            "pide retiro de residuos",
    "condiciones": "No se leyeron condiciones comerciales ni hay presupuesto con que comparar",
}
NOTA_SIN_DATO = ("; no se pondera y su peso se reparte entre los criterios con dato, así que no "
                 "cambia el orden")


_FALTA_AL_OFERENTE = {
    "cumplimiento": "No tiene plan cumplido (PPC), contratos con aumentos de obra, F30-1 ni "
                    "adjudicaciones públicas con dato de readjudicación",
    "plazo": "No tiene contratos anteriores con días de atraso conocidos",
    "seguridad_y_residuos": "No tiene certificado de mutualidad ni dato de retiro de residuos",
    "condiciones": "No se leyeron sus condiciones comerciales",
}
NOTA_FALTA_AL_OFERENTE = "; su puntaje se calcula con los criterios en que sí tiene dato"


def faltantes_del_oferente(por_criterio: Mapping[str, float | None],
                           pesos: Mapping[str, float]) -> dict[str, str]:
    """Criterios con peso en que este oferente no tiene dato, con qué le faltó."""
    return {k: _FALTA_AL_OFERENTE.get(k, "Sin datos para este criterio") + NOTA_FALTA_AL_OFERENTE
            for k, peso in pesos.items() if peso > 0 and por_criterio.get(k) is None}


def criterios_sin_dato(filas: Sequence[FilaRanking], pesos: Mapping[str, float]) -> dict[str, str]:
    """Criterios con peso en que ningún oferente tiene dato, con la explicación para el front."""
    return {k: _POR_QUE_SIN_DATO.get(k, "Ningún oferente tiene datos para este criterio")
            + NOTA_SIN_DATO
            for k, peso in pesos.items()
            if peso > 0 and filas and all(f.por_criterio.get(k) is None for f in filas)}


def pesos_indicadores(pesos: Mapping[str, float], config: Config) -> dict[str, float]:
    resultado: dict[str, float] = {}
    for criterio, peso in pesos.items():
        for indicador, fraccion in config.criterios[criterio].items():
            resultado = {**resultado, indicador: resultado.get(indicador, 0.0) + peso * fraccion}
    return resultado


def pesos_pilares(pesos_ind: Mapping[str, float], config: Config) -> dict[str, float]:
    resultado: dict[str, float] = {}
    for indicador, peso in pesos_ind.items():
        pilar = config.indicadores[indicador]
        resultado = {**resultado, pilar: round(resultado.get(pilar, 0.0) + peso, 2)}
    return resultado


def _promedio(puntajes: Mapping[str, float | None], pesos: Mapping[str, float],
              claves: Sequence[str]) -> float | None:
    con_dato = [k for k in claves if puntajes.get(k) is not None and pesos.get(k, 0) > 0]
    total = sum(pesos[k] for k in con_dato)
    if not total:
        return None
    return round(100 * sum(pesos[k] * puntajes[k] for k in con_dato) / total, 1)


def historial(ficha: FichaProveedor | None) -> str:
    if ficha is None or ficha.sin_historia:
        return "Sin historia contigo"
    readj = sum(1 for c in ficha.contratos if c.readjudicada)
    if readj:
        total = sum(1 for c in ficha.contratos if c.readjudicada is not None)
        return f"{readj} de {total} adjudicaciones readjudicadas a otro"
    if ficha.contratos and not any(c.ejecutado for c in ficha.contratos):
        n = len(ficha.contratos)  # solo adjudicaciones públicas: sin aumento ni atraso conocidos
        return f"{n} adjudicación, sin readjudicar" if n == 1 else f"{n} adjudicaciones, ninguna readjudicada"
    n = len(ficha.contratos)
    con_aumento = sum(1 for c in ficha.contratos if c.aumento_pct > 0)
    atraso = sum(c.atraso_dias for c in ficha.contratos)
    contratos = f"{n} contrato" if n == 1 else f"{n} contratos"
    if con_aumento:
        return f"{con_aumento} de {n} con aumento de obra"
    if atraso:
        return f"{contratos} · {atraso} días de atraso"
    return f"{contratos} · sin aumentos" if n else f"PPC {ficha.ppc:.0f} %"


def puntaje_precio(ajustado: float, minimo: float, penalizacion: float) -> float | None:
    if minimo <= 0:
        return None
    exceso = ajustado / minimo - 1
    return round(min(1.0, max(0.0, 1 - penalizacion * exceso)), 4)


def _puntajes(oferente: str, ajustados: Mapping[str, float], ficha: FichaProveedor | None,
              config: Config, extras: Mapping[str, float | None]) -> dict[str, float | None]:
    minimo = min(ajustados.values())
    base = {"precio_ajustado": puntaje_precio(ajustados[oferente], minimo,
                                              config.penalizacion_precio)}
    return {**base, **{i.clave: i.puntaje for i in (ficha.indicadores if ficha else ())},
            **extras}


def pesos_del_oferente(puntajes: Mapping[str, float | None], pesos: Mapping[str, float],
                       pesos_ind: Mapping[str, float], config: Config) -> dict[str, float]:
    """Los pesos por indicador para este oferente: si no tiene ningún dato de un criterio con
    respaldo (`config.respaldos`) pero sí del indicador de respaldo, ese indicador lleva el peso
    del criterio. A los demás oferentes no les cambia nada."""
    efectivos = dict(pesos_ind)
    for criterio, respaldo in config.respaldos.items():
        claves = config.criterios.get(criterio, {})
        if (pesos.get(criterio, 0) <= 0 or puntajes.get(respaldo) is None
                or any(puntajes.get(k) is not None for k in claves)):
            continue
        efectivos = {**efectivos,
                     respaldo: efectivos.get(respaldo, 0.0) + pesos[criterio] * sum(claves.values())}
    return efectivos


def _claves_criterio(criterio: str, config: Config) -> list[str]:
    respaldo = config.respaldos.get(criterio)
    return [*config.criterios[criterio], *([respaldo] if respaldo else [])]


def _pilares_visibles(pesos_ind: Mapping[str, float], config: Config) -> list[str]:
    """Pilares con algún indicador ponderado (los presets antiguos ven los mismos 5 de siempre)."""
    return sorted({config.indicadores[i] for i, p in pesos_ind.items() if p > 0})


def _posiciones(valores: Mapping[str, float], ascendente: bool) -> dict[str, int]:
    orden = sorted(valores, key=lambda k: valores[k] if ascendente else -valores[k])
    return {k: i + 1 for i, k in enumerate(orden)}


def ranking(cotizaciones: Sequence[Cotizacion], ajustados: Mapping[str, float],
            fichas: Sequence[FichaProveedor], preset: str, config: Config,
            extras: Mapping[str, Mapping[str, float | None]] | None = None) -> Ranking:
    """`extras`: indicadores calculados afuera por oferente (p. ej. los del criterio
    `condiciones`); solo cuentan si el preset les da peso."""
    if preset not in config.presets:
        raise PresetDesconocido(preset)
    sin_datos = tuple(
        SinDatos(oferente=c.oferente, corto=c.recepcion.corto,
                 razon=RAZON_USD if c.en_moneda_extranjera else
                 "Sin neto ofertado: no se pudo leer una tabla de precios")
        for c in cotizaciones if c.en_moneda_extranjera or c.neto_ofertado <= 0
        or ajustados.get(c.oferente, 0) <= 0
    )
    excluidos = {s.oferente for s in sin_datos}
    cotizaciones = tuple(c for c in cotizaciones if c.oferente not in excluidos)
    ajustados = {o: v for o, v in ajustados.items() if o not in excluidos}
    if not cotizaciones:
        return Ranking(preset=preset, pesos=dict(config.presets[preset]), filas=(),
                       pilares=pesos_pilares(pesos_indicadores(config.presets[preset], config),
                                             config), sin_datos=sin_datos)
    pesos = config.presets[preset]
    pesos_ind = pesos_indicadores(pesos, config)
    por_oferente = {f.oferente: f for f in fichas}
    puntajes = {c.oferente: _puntajes(c.oferente, ajustados, por_oferente.get(c.oferente), config,
                                      (extras or {}).get(c.oferente, {}))
                for c in cotizaciones}
    efectivos = {o: pesos_del_oferente(p, pesos, pesos_ind, config) for o, p in puntajes.items()}
    totales = {o: _promedio(p, efectivos[o], list(efectivos[o])) or 0.0
               for o, p in puntajes.items()}
    desempate = {o: totales[o] - ajustados[o] * 1e-12 for o in totales}
    pos = _posiciones(desempate, ascendente=False)
    pos_precio = _posiciones({c.oferente: c.neto_ofertado for c in cotizaciones}, ascendente=True)
    pos_ajustado = _posiciones(dict(ajustados), ascendente=True)
    filas = tuple(
        FilaRanking(
            oferente=c.oferente, corto=c.recepcion.corto, ofertado=round(c.neto_ofertado),
            ajustado=ajustados[c.oferente], puntaje=round(totales[c.oferente]),
            posicion_por_precio=pos_precio[c.oferente], posicion_ajustado=pos_ajustado[c.oferente],
            posicion=pos[c.oferente], historial=historial(por_oferente.get(c.oferente)),
            sin_historia=(f := por_oferente.get(c.oferente)) is None or f.sin_historia,
            por_criterio={k: _promedio(puntajes[c.oferente], efectivos[c.oferente],
                                       _claves_criterio(k, config))
                          for k in pesos},
            por_pilar={p: _promedio(puntajes[c.oferente], efectivos[c.oferente],
                                    [i for i, q in config.indicadores.items() if q == p])
                       for p in _pilares_visibles(pesos_ind, config)},
        )
        for c in cotizaciones
    )
    globales = criterios_sin_dato(filas, pesos)
    filas = tuple(f.model_copy(update={"criterios_sin_dato": {
        k: v for k, v in faltantes_del_oferente(f.por_criterio, pesos).items()
        if k not in globales}}) for f in filas)
    return Ranking(preset=preset, pesos=dict(pesos), filas=tuple(sorted(filas, key=lambda f: f.posicion)),
                   pilares=pesos_pilares(pesos_ind, config), sin_datos=sin_datos,
                   criterios_sin_dato=globales)
