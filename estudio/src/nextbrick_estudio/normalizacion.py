"""Paso 02 · Lleva cada cotización a NETO en CLP antes de comparar (moneda e IVA).

- UF → CLP con la UF del día de recepción de la cotización (se guarda cuál y de qué fecha).
- IVA incluido → se divide por 1,19 (salvo las filas «neto» y la del IVA, que ya son netas).
- Los valores originales no se pierden: `NormalizacionMoneda` guarda moneda, IVA, factor,
  UF usada y el neto tal como venía.

También arma el hallazgo `iva_o_moneda`: cuando se normalizó algo (para que la persona lo vea y
confirme) o cuando el IVA es desconocido y sus precios quedan ≈ 19 % sobre los demás (sospecha
de IVA mal declarado). La persona puede corregir la detección (`renormalizar`).
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from datetime import date, datetime
from pathlib import Path

from nextbrick_estudio.config import ConfigUF
from nextbrick_estudio.indice import mediana_pu_otros, partidas
from nextbrick_estudio.lectura import neto_ofertado, total_declarado
from nextbrick_estudio.modelos import (
    Alerta,
    Cotizacion,
    EstadoIVA,
    Fuente,
    LineaCruda,
    Moneda,
    MonedaLeida,
    NormalizacionMoneda,
    Origen,
    TipoAlerta,
    ValorUF,
)
from nextbrick_estudio.moneda_iva import (
    AVISO_USD,
    FACTOR_IVA,
    IVA_CHILE,
    detectar,
    escalar,
    factor_linea,
    factor_partidas,
)
from nextbrick_estudio.numeros import mediana
from nextbrick_estudio.textos import cifra, fecha
from nextbrick_estudio.uf import fuente_legible, obtener_uf
from nextbrick_estudio.uf_historica import UFEnFecha, uf_por_fecha_por_defecto

logger = logging.getLogger("nextbrick.estudio.normalizacion")

# (UF, aviso o None) para la fecha ISO de recepción de una cotización.
ProveedorUF = Callable[[str], tuple[ValorUF, str | None]]

TOLERANCIA_SOSPECHA = 0.04  # P.U. entre 1,15 y 1,23 veces la mediana de los otros: sospecha
MIN_PARTIDAS_SOSPECHA = 3
AVISO_SUMA = "La suma de las líneas"
MOTIVO_NORMALIZADA = "normalizada"
MOTIVO_SOSPECHA = "sospecha_iva"
MOTIVO_EXTRANJERA = "moneda_extranjera"  # vino en USD: se avisa y no se compara


def _uf_cl(valor: float) -> str:
    """39643.56 → «$39.643,56» (formato chileno)."""
    return "$" + f"{valor:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


# --- UF del día de recepción --------------------------------------------------------------------

def dia_en_chile(recibido_en: str) -> date | None:
    try:
        momento = datetime.fromisoformat(recibido_en)
    except (TypeError, ValueError):
        return None
    if momento.tzinfo is None:
        return momento.date()
    try:
        from zoneinfo import ZoneInfo
        return momento.astimezone(ZoneInfo("America/Santiago")).date()
    except Exception:  # noqa: BLE001 - sin base de zonas horarias
        return momento.date()


def _uf_historica(dia: date) -> UFEnFecha:
    return uf_por_fecha_por_defecto().uf_en(dia)


def proveedor_uf(config: ConfigUF, uf_motor: ValorUF | None = None,
                 uf_en: Callable[[date], UFEnFecha] = _uf_historica) -> ProveedorUF:
    """La UF del día de recepción. Si es el día de la UF del motor, esa (sin red); si no,
    la UF por fecha (`uf_historica`: caché y mindicador.cl); si no hay valor de ese día, la UF
    del motor (o la del día) y un aviso."""

    def del_dia(dia: date) -> ValorUF | None:
        try:
            encontrada = uf_en(dia)
        except Exception:  # noqa: BLE001 - red o caché caídas: se usa el respaldo y se avisa
            logger.warning("No se pudo obtener la UF del %s", dia, exc_info=True)
            return None
        return None if encontrada.aproximada else encontrada.valor

    def uf_para(recibido_en: str) -> tuple[ValorUF, str | None]:
        dia = dia_en_chile(recibido_en)
        if dia is not None and uf_motor is not None and uf_motor.fecha == dia.isoformat():
            return uf_motor, None
        encontrada = del_dia(dia) if dia is not None else None
        if encontrada is not None:
            return encontrada, None
        respaldo = uf_motor or obtener_uf(config)
        cuando = fecha(dia) if dia else "día de la recepción"
        return respaldo, (f"No se obtuvo la UF del {cuando}: se usó la del "
                          f"{fecha(respaldo.fecha)} "
                          f"({_uf_cl(respaldo.valor_clp)}).")

    return uf_para


# --- Normalizar una cotización ------------------------------------------------------------------

def _avisos_con_suma(avisos: Sequence[str], lineas: Sequence[LineaCruda],
                     declarado: float | None, tolerancia_pct: float) -> tuple[str, ...]:
    """El aviso «la suma no da el neto declarado» se vuelve a calcular sobre lo normalizado."""
    otros = tuple(a for a in avisos if not a.startswith(AVISO_SUMA))
    suma = neto_ofertado(lineas)
    if declarado and abs(suma - declarado) > tolerancia_pct / 100 * declarado:
        return (*otros, f"{AVISO_SUMA} ({cifra(suma)}) no da el neto declarado "
                        f"({cifra(declarado)})")
    return otros


def _aplicar(lineas: Sequence[LineaCruda], moneda: MonedaLeida, iva: EstadoIVA,
             uf_clp: float | None) -> tuple[LineaCruda, ...]:
    return tuple(escalar(l, factor_linea(l, moneda, iva, uf_clp)) for l in lineas)


def _uf_si_hace_falta(moneda: MonedaLeida, recibido_en: str, uf_para: ProveedorUF
                      ) -> tuple[ValorUF | None, str | None]:
    return uf_para(recibido_en) if moneda == "UF" else (None, None)


def normalizar_cotizacion(
    archivo: Path, lineas: tuple[LineaCruda, ...], declarado: float | None,
    avisos: tuple[str, ...], recibido_en: str, uf_para: ProveedorUF, tolerancia_pct: float,
) -> tuple[tuple[LineaCruda, ...], float | None, tuple[str, ...], NormalizacionMoneda]:
    """Detecta moneda e IVA y devuelve líneas, neto declarado y avisos ya en CLP neto."""
    det = detectar(archivo, lineas, tolerancia_pct)
    uf, aviso_uf = _uf_si_hace_falta(det.moneda, recibido_en, uf_para)
    uf_clp = uf.valor_clp if uf else None
    normalizadas = _aplicar(lineas, det.moneda, det.iva, uf_clp)
    nuevo_declarado = total_declarado(normalizadas) if normalizadas else declarado
    cambio = normalizadas != lineas
    norm = NormalizacionMoneda(
        moneda_original=det.moneda, iva_original=det.iva,
        factor_aplicado=round(factor_partidas(det.moneda, det.iva, uf_clp), 8),
        uf_usada=uf, neto_original=round(neto_ofertado(lineas), 2) if lineas else None,
        evidencias=det.evidencias,
        aviso=" ".join((*det.avisos, *((aviso_uf,) if aviso_uf else ()))) or None,
    )
    nuevos_avisos = (_avisos_con_suma(avisos, normalizadas, nuevo_declarado, tolerancia_pct)
                     if cambio else avisos)
    return normalizadas, nuevo_declarado, nuevos_avisos, norm


def renormalizar(cot: Cotizacion, moneda: Moneda | None, iva: EstadoIVA | None,
                 uf_para: ProveedorUF, tolerancia_pct: float) -> Cotizacion:
    """La corrección de la persona: rehace la normalización con la moneda y/o el IVA que dice.
    Parte de las líneas ya normalizadas: deshace el factor anterior línea a línea."""
    previa = cot.normalizacion or NormalizacionMoneda()
    nueva_moneda = moneda or previa.moneda_original
    nuevo_iva = iva or previa.iva_original
    uf_previa = previa.uf_usada.valor_clp if previa.uf_usada else None
    uf, aviso_uf = ((previa.uf_usada, None) if nueva_moneda == "UF" and previa.uf_usada
                    else _uf_si_hace_falta(nueva_moneda, cot.recepcion.recibido_en, uf_para))
    uf_clp = uf.valor_clp if uf else None
    lineas = tuple(
        l.model_copy(update={"cruda": escalar(
            l.cruda, factor_linea(l.cruda, nueva_moneda, nuevo_iva, uf_clp)
            / factor_linea(l.cruda, previa.moneda_original, previa.iva_original, uf_previa))})
        for l in cot.lineas)
    crudas = tuple(l.cruda for l in lineas)
    declarado = total_declarado(crudas) if crudas else cot.total_declarado
    norm = previa.model_copy(update={
        "moneda_original": nueva_moneda, "iva_original": nuevo_iva,
        "factor_aplicado": round(factor_partidas(nueva_moneda, nuevo_iva, uf_clp), 8),
        "uf_usada": uf, "manual": True,
        "aviso": aviso_uf,
    })
    return cot.model_copy(update={
        "lineas": lineas, "total_declarado": declarado,
        "neto_ofertado": round(neto_ofertado(crudas)),
        "avisos_lectura": _avisos_con_suma(cot.avisos_lectura, crudas, declarado, tolerancia_pct),
        "normalizacion": norm,
    })


# --- Hallazgo iva_o_moneda ----------------------------------------------------------------------

_MONEDA_TXT = {"UF": "en UF", "CLP": "en pesos", "USD": "en dólares (USD)"}
_IVA_TXT = {"incluido": "con IVA incluido", "neto": "neto (sin IVA)", "exento": "exento de IVA",
            "desconocido": "sin saber si trae IVA"}
ANTES_SE_LEIA = " (antes se leía así; lo corrigió una persona)"


def evidencias_vigentes(n: NormalizacionMoneda) -> tuple[Fuente, ...]:
    """La evidencia de la moneda/IVA tal como rige hoy. Si una persona la corrigió, primero va lo
    que quedó y la lectura original se cita como lo que «antes se leía», no como vigente."""
    if not n.manual:
        return n.evidencias
    quedo = Fuente(texto=f"Moneda e IVA corregidos por una persona: quedó "
                         f"{_MONEDA_TXT.get(n.moneda_original, n.moneda_original)}, "
                         f"{_IVA_TXT.get(n.iva_original, n.iva_original)}")
    antes = tuple(e.model_copy(update={"texto": f"{e.texto}{ANTES_SE_LEIA}"})
                  for e in n.evidencias)
    return (quedo, *antes)


def _fuentes_normalizada(n: NormalizacionMoneda) -> tuple[Fuente, ...]:
    uf = (fuente_legible(n.uf_usada),) if n.uf_usada else ()
    vigentes = evidencias_vigentes(n)
    if not n.manual:
        return (*vigentes, *uf)
    return (vigentes[0], *uf, *vigentes[1:])  # lo que quedó y la UF que rige, antes de lo viejo


def _normalizada(cot: Cotizacion, n: NormalizacionMoneda) -> Alerta:
    iva_clp = round(cot.neto_ofertado * IVA_CHILE) if n.iva_original == "incluido" else None
    return Alerta(
        paso="02", tipo=TipoAlerta.IVA_O_MONEDA, codigo=None, oferente=cot.oferente,
        valor=n.neto_original, referencia=cot.neto_ofertado, delta_pct=None,
        unidad=n.moneda_original, origen=Origen(archivo=cot.recepcion.archivo),
        fuentes=_fuentes_normalizada(n),
        diferencia_clp=iva_clp, normalizacion=n, motivo=MOTIVO_NORMALIZADA,
    )


def razon_pu_otros(cot: Cotizacion, cotizaciones: Sequence[Cotizacion]) -> tuple[float, int] | None:
    """Mediana de (P.U. propio / mediana de P.U. de los otros) y en cuántas partidas."""
    razones = [p.pu / ref for codigo, p in partidas(cot).items() if p.pu
               for ref in (mediana_pu_otros(cotizaciones, cot.oferente, codigo),) if ref]
    if len(razones) < MIN_PARTIDAS_SOSPECHA:
        return None
    return mediana(razones), len(razones)  # type: ignore[return-value]


def _sospecha(cot: Cotizacion, cotizaciones: Sequence[Cotizacion]) -> Alerta | None:
    n = cot.normalizacion
    if n is None or n.iva_original != "desconocido":
        return None
    razon = razon_pu_otros(cot, cotizaciones)
    if razon is None or abs(razon[0] - FACTOR_IVA) > TOLERANCIA_SOSPECHA:
        return None
    sin_iva = round(cot.neto_ofertado / FACTOR_IVA)
    pct = round((razon[0] - 1) * 100, 1)
    return Alerta(
        paso="02", tipo=TipoAlerta.IVA_O_MONEDA, codigo=None, oferente=cot.oferente,
        valor=cot.neto_ofertado, referencia=sin_iva, delta_pct=pct, unidad="CLP",
        origen=Origen(archivo=cot.recepcion.archivo),
        fuentes=(Fuente(texto=f"Cotizaciones de la licitación: sus P.U. quedan {pct}% sobre la "
                              f"mediana de los otros oferentes en {razon[1]} partidas (≈ IVA "
                              "19 %), y el archivo no dice si trae IVA"),),
        diferencia_clp=cot.neto_ofertado - sin_iva, normalizacion=n, motivo=MOTIVO_SOSPECHA,
    )


def _extranjera(cot: Cotizacion, n: NormalizacionMoneda) -> Alerta:
    return Alerta(
        paso="02", tipo=TipoAlerta.IVA_O_MONEDA, codigo=None, oferente=cot.oferente,
        valor=n.neto_original, referencia=None, delta_pct=None, unidad=n.moneda_original,
        origen=Origen(archivo=cot.recepcion.archivo),
        fuentes=(*evidencias_vigentes(n), Fuente(texto=AVISO_USD)),
        normalizacion=n, motivo=MOTIVO_EXTRANJERA,
    )


def alertas_iva_moneda(cotizaciones: Sequence[Cotizacion]) -> tuple[Alerta, ...]:
    """Una alerta por cotización normalizada, otra por sospecha de IVA mal declarado y otra
    por cotización en dólares (no se convierte). No ajustan el precio: las ve una persona."""
    extranjeras = tuple(_extranjera(c, c.normalizacion) for c in cotizaciones
                        if c.en_moneda_extranjera and c.normalizacion is not None)
    comparables = tuple(c for c in cotizaciones if not c.en_moneda_extranjera)
    normalizadas = tuple(_normalizada(c, c.normalizacion) for c in comparables
                         if c.normalizacion is not None and c.normalizacion.factor_aplicado != 1.0)
    sospechas = tuple(a for a in (_sospecha(c, comparables) for c in comparables) if a)
    return (*extranjeras, *normalizadas, *sospechas)


def json_normalizacion(n: NormalizacionMoneda | None) -> dict:
    """Claves nuevas de cada cotización en la API (null si se guardó antes de normalizar)."""
    if n is None:
        return {"moneda_original": None, "iva_original": None, "factor_aplicado": None,
                "uf_usada": None, "normalizacion_manual": False, "aviso_normalizacion": None,
                "evidencias_normalizacion": []}
    uf = n.uf_usada
    return {
        "moneda_original": n.moneda_original, "iva_original": n.iva_original,
        "factor_aplicado": n.factor_aplicado,
        "uf_usada": ({"fecha": uf.fecha, "valor_clp": uf.valor_clp,
                      "fuente": uf.fuente.model_dump(), "ficticio": uf.ficticio} if uf else None),
        "normalizacion_manual": n.manual, "aviso_normalizacion": n.aviso,
        "evidencias_normalizacion": [f.model_dump() for f in evidencias_vigentes(n)],
    }
