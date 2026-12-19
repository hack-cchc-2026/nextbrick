"""Paso 02 · Detecta la moneda (CLP, UF o USD) y el IVA de una cotización. Solo código: es dato crudo.

En Chile unas cotizaciones llegan con IVA incluido y otras netas, unas en pesos y otras en UF:
compararlas sin normalizar mete errores de 19 % o más. La detección mira dos cosas:

- El texto del archivo (encabezados, títulos, notas): «IVA incluido», «valores netos», «+ IVA»,
  «exento», «UF», «$».
- Las filas de totales: si hay neto y total con neto × 1,19 ≈ total, las partidas que suman el
  total traen IVA y las que suman el neto son netas. Esa cuenta manda sobre el texto.

Si no se puede saber, el IVA queda `desconocido` con un aviso (nunca se inventa).
"""

from __future__ import annotations

import logging
import re
from collections.abc import Sequence
from pathlib import Path
from typing import NamedTuple

from nextbrick_estudio.lectura import es_iva, leer_grillas, neto_ofertado
from nextbrick_estudio.modelos import (
    EstadoIVA,
    Fuente,
    LineaCruda,
    MonedaLeida,
    Origen,
    TipoLinea,
)
from nextbrick_estudio.numeros import mediana, normalizar_texto, sin_tildes

logger = logging.getLogger("nextbrick.estudio.moneda_iva")

IVA_CHILE = 0.19
FACTOR_IVA = 1 + IVA_CHILE
# Un P.U. mediano sobre esto no es UF (serían más de ~190 millones de pesos por unidad).
MAX_PU_MEDIANO_UF = 5000.0

# «Bruto» solo dice IVA si califica un monto («precio bruto», «valor unitario bruto», «montos
# brutos») o es la celda entera (encabezado «Bruto»); en una descripción («madera en bruto»,
# «PINO … MT BRUTO») es el material sin cepillar.
_INCLUIDO = re.compile(r"iva\s*incl|inclu\w*\s+(el\s+)?iva|con\s+iva\b"
                       r"|\b(precio|valor|monto|importe|total)\w*\s+(\w+\s+)?brutos?\b"
                       r"|^brutos?$")
_NETO = re.compile(r"(valor|precio|monto)\w*\s+neto|\+\s*iva|\bmas\s+iva|no\s+inclu\w*\s+(el\s+)?iva"
                   r"|\bsin\s+iva|iva\s+no\s+incl|netos?\s+de\s+iva")
_EXENTO = re.compile(r"\bexent[oa]s?\b|\bno\s+afect[oa]s?\b")
_FILA_TOTAL = re.compile(r"^\s*(sub\s*)?total|^\s*iva\b")
_UF = re.compile(r"\buf\b")
# Menciones de la UF que no dicen la moneda de los precios (valor de referencia, reajuste).
_UF_REFERENCIA = re.compile(r"valor\s+(de\s+la\s+)?uf\b|\buf\s+(del?\s+dia|al\s|referencial)"
                            r"|\buf\s*[:=]\s*\$?\s*\d|reajust\w*|indexad\w*|variaci\w+\s+de"
                            r"|\bsegun\s+(la\s+)?uf\b")
_CLP = re.compile(r"\$|\bclp\b|\bpesos\b")
# Dólares: solo en una celda que habla de precios/totales/moneda, o en una celda corta («USD»,
# «US$»). «Reajuste según tipo de cambio del dólar» en una nota no dice la moneda de los precios.
_USD = re.compile(r"\busd\b|\bus\s?\$|\bu\.s\.\s?\$|\bdolar(es)?\b|\bdollars?\b")
_USD_CONTEXTO = re.compile(r"precio|p\.?\s?u\b|unitario|total|valor|monto|moneda|importe")
_USD_REFERENCIA = re.compile(r"cambio|reajust\w*|indexad\w*|referencia")
MAX_CELDA_CORTA = 12
AVISO_USD = ("La cotización viene en dólares (USD) y NextBrick no convierte dólares: no se "
             "compara con las demás ni entra al ranking. Pide la oferta en pesos o UF.")


class Celda(NamedTuple):
    origen: Origen
    texto: str


class Cita(NamedTuple):
    """Una celda del archivo y lo que dice (p. ej. «valores en UF»). Dos citas de la misma celda
    se juntan en una sola fuente (`unir_citas`)."""

    celda: Celda
    que: str


Evidencia = Fuente | Cita


class Deteccion(NamedTuple):
    moneda: MonedaLeida
    iva: EstadoIVA
    evidencias: tuple[Fuente, ...]
    avisos: tuple[str, ...]


def _cl(valor: float) -> str:
    """Monto con punto de miles (formato chileno): 98052497 → «98.052.497»."""
    return f"{valor:,.0f}".replace(",", ".")


def _texto(valor: str) -> str:
    return " ".join(sin_tildes(valor.lower()).split())


def _hoja(hoja: str | None) -> str | None:
    """«hoja Resumen»; de un PDF la hoja ya es «página N» y no se le antepone nada."""
    if not hoja:
        return None
    return hoja if hoja.lower().startswith("página") else f"hoja {hoja}"


def _cita(origen: Origen) -> str:
    partes = (origen.archivo, _hoja(origen.hoja),
              f"fila {origen.fila}" if origen.fila else None)
    return ", ".join(p for p in partes if p)


def _fuente(celda: Celda, que: str) -> Fuente:
    return Fuente(texto=f"{_cita(celda.origen)}: «{celda.texto.strip()[:80]}» ({que})")


def unir_citas(evidencias: Sequence[Evidencia]) -> tuple[Fuente, ...]:
    """Una fuente por celda: si la misma celda respalda la moneda y el IVA, sale una vez con
    ambas lecturas («valores en UF; IVA neto»), en el lugar de su primera aparición."""
    por_celda: dict[Celda, list[str]] = {}
    for e in evidencias:
        if isinstance(e, Cita) and e.que not in por_celda.setdefault(e.celda, []):
            por_celda[e.celda].append(e.que)
    fuentes = (e if isinstance(e, Fuente) else _fuente(e.celda, "; ".join(por_celda.pop(e.celda)))
               for e in evidencias if isinstance(e, Fuente) or e.celda in por_celda)
    return tuple(dict.fromkeys(fuentes))


# --- Textos del archivo -----------------------------------------------------------------------

def _celdas_grilla(archivo: Path) -> tuple[Celda, ...]:
    return tuple(
        Celda(Origen(archivo=archivo.name, hoja=hoja, fila=n), str(valor))
        for hoja, grilla in leer_grillas(archivo)
        for n, fila in enumerate(grilla, start=1)
        for valor in fila if valor is not None and str(valor).strip()
    )


def _celdas_pdf(archivo: Path) -> tuple[Celda, ...]:
    import pdfplumber

    with pdfplumber.open(archivo) as pdf:
        return tuple(
            Celda(Origen(archivo=archivo.name, hoja=f"página {n}"), linea)
            for n, pagina in enumerate(pdf.pages, start=1)
            for linea in (pagina.extract_text() or "").splitlines() if linea.strip()
        )


def celdas_de(archivo: Path) -> tuple[Celda, ...]:
    """Todos los textos del archivo con su origen. Si no se puede leer, ninguno (y se avisa)."""
    try:
        return _celdas_pdf(archivo) if archivo.suffix.lower() == ".pdf" else _celdas_grilla(archivo)
    except Exception:
        logger.warning("No se pudieron leer los textos de %s para detectar moneda e IVA",
                       archivo.name, exc_info=True)
        return ()


# --- IVA ----------------------------------------------------------------------------------------

def _iva_por_texto(celdas: Sequence[Celda]) -> dict[EstadoIVA, tuple[Celda, ...]]:
    """Qué dice el texto. Las filas de totales («Total con IVA») no cuentan como «incluido»:
    también aparecen en las cotizaciones netas."""
    textos = [(c, _texto(c.texto)) for c in celdas]
    neto = tuple(c for c, t in textos if _NETO.search(t))
    incluido = tuple(c for c, t in textos if _INCLUIDO.search(t) and not _NETO.search(t)
                     and not _FILA_TOTAL.search(t))
    exento = tuple(c for c, t in textos if _EXENTO.search(t))
    encontrados: dict[EstadoIVA, tuple[Celda, ...]] = {
        "incluido": incluido, "neto": neto, "exento": exento}
    return {k: v for k, v in encontrados.items() if v}


def _cerca(a: float, b: float, tol: float) -> bool:
    return abs(a - b) <= max(1.0, tol * abs(b))


def _con_total(lineas: Sequence[LineaCruda], tipos: tuple[TipoLinea, ...]) -> list[LineaCruda]:
    return [l for l in lineas if l.tipo in tipos and l.total is not None]


def _filas_totales(lineas: Sequence[LineaCruda]
                   ) -> tuple[LineaCruda | None, LineaCruda | None]:
    """(fila «neto», fila «total» posterior que no es neto ni la fila del IVA)."""
    resumen = _con_total(lineas, (TipoLinea.SUBTOTAL, TipoLinea.RECARGO))
    netos = [l for l in resumen if "neto" in normalizar_texto(l.descripcion).split()]
    if not netos:
        return None, None
    neto = netos[-1]
    despues = resumen[resumen.index(neto) + 1:]
    totales = [l for l in despues if normalizar_texto(l.descripcion).startswith("total")
               and "neto" not in normalizar_texto(l.descripcion)]
    return neto, (totales[-1] if totales else None)


def iva_por_totales(lineas: Sequence[LineaCruda], tol: float
                    ) -> tuple[EstadoIVA, Fuente] | None:
    """Lo que dicen las cuentas. None si las filas de totales no permiten saberlo."""
    neto, total = _filas_totales(lineas)
    if neto is None or neto.total is None:
        return None
    suma = neto_ofertado(lineas)
    if total is not None and total.total is not None and _cerca(neto.total * FACTOR_IVA,
                                                                total.total, tol):
        cuenta = (f"{_cita(neto.origen)}: neto {_cl(neto.total)} × 1,19 = total "
                  f"{_cl(total.total)} ({_cita(total.origen)})")
        if _cerca(suma, total.total, tol):
            return "incluido", Fuente(texto=f"{cuenta}; las partidas suman el total: traen IVA")
        if _cerca(suma, neto.total, tol):
            return "neto", Fuente(texto=f"{cuenta}; las partidas suman el neto")
        return None
    if _cerca(suma, neto.total, tol):
        return "neto", Fuente(texto=f"{_cita(neto.origen)}: las partidas suman la fila "
                                    f"«{neto.descripcion}» ({_cl(neto.total)})")
    return None


def _decidir_iva(lineas: Sequence[LineaCruda], celdas: Sequence[Celda], tol: float
                 ) -> tuple[EstadoIVA, tuple[Evidencia, ...], tuple[str, ...]]:
    por_texto = _iva_por_texto(celdas)
    por_totales = iva_por_totales(lineas, tol)
    if por_totales is not None:
        estado, fuente = por_totales
        apoyo = tuple(Cita(c, f"IVA {estado}") for c in por_texto.get(estado, ())[:1])
        contra = [k for k in por_texto if k != estado and {k, estado} == {"incluido", "neto"}]
        avisos = tuple(f"El texto dice IVA {k} pero los totales indican IVA {estado}: se usó "
                       f"lo de los totales." for k in contra)
        return estado, (fuente, *apoyo), avisos
    if "incluido" in por_texto and "neto" in por_texto:
        citas = "; ".join(_cita(por_texto[k][0].origen) for k in ("incluido", "neto"))
        return "desconocido", (), (f"El archivo dice a la vez IVA incluido y valores netos "
                                   f"({citas}): no se pudo saber si trae IVA.",)
    for estado in ("incluido", "exento", "neto"):
        if estado in por_texto:
            return estado, (Cita(por_texto[estado][0], f"IVA {estado}"),), ()
    return "desconocido", (), ("No se encontró si los valores traen IVA (ni texto ni filas de "
                               "neto, IVA y total): se comparan tal como vienen.",)


# --- Moneda -------------------------------------------------------------------------------------

def _es_usd(texto: str) -> bool:
    return bool(_USD.search(texto)) and not _USD_REFERENCIA.search(texto) and (
        len(texto) <= MAX_CELDA_CORTA or bool(_USD_CONTEXTO.search(texto)))


def _decidir_moneda(lineas: Sequence[LineaCruda], celdas: Sequence[Celda]
                    ) -> tuple[MonedaLeida, tuple[Evidencia, ...], tuple[str, ...]]:
    textos = [(c, _texto(c.texto)) for c in celdas]
    usd = [c for c, t in textos if _es_usd(t)]
    if usd:
        return "USD", (Cita(usd[0], "valores en dólares (USD)"),), (AVISO_USD,)
    uf = [c for c, t in textos if _UF.search(t) and not _UF_REFERENCIA.search(t)]
    clp = [c for c, t in textos if _CLP.search(t)]
    if not uf:
        return "CLP", tuple(Cita(c, "pesos") for c in clp[:1]), ()
    pu_mediano = mediana(l.pu for l in lineas if l.tipo == TipoLinea.PARTIDA and l.pu)
    if pu_mediano is not None and pu_mediano > MAX_PU_MEDIANO_UF:
        return "CLP", (), (f"{_cita(uf[0].origen)} menciona UF, pero los P.U. (mediana "
                           f"{_cl(pu_mediano)}) son de pesos: se tomaron como CLP.",)
    return "UF", (Cita(uf[0], "valores en UF"),), ()


def detectar(archivo: Path, lineas: Sequence[LineaCruda], tolerancia_pct: float) -> Deteccion:
    """Moneda e IVA de la cotización, con la evidencia (fuentes) y los avisos."""
    celdas = celdas_de(archivo)
    moneda, ev_moneda, av_moneda = _decidir_moneda(lineas, celdas)
    iva, ev_iva, av_iva = _decidir_iva(lineas, celdas, tolerancia_pct / 100)
    evidencias = unir_citas((*ev_moneda, *ev_iva))
    return Deteccion(moneda, iva, evidencias, (*av_moneda, *av_iva))


# --- Aplicar ------------------------------------------------------------------------------------

def _neta_por_rotulo(linea: LineaCruda) -> bool:
    """La fila del IVA y las filas «neto» no se dividen por 1,19: ya son lo que dicen."""
    if es_iva(linea):
        return True
    return linea.tipo == TipoLinea.SUBTOTAL and "neto" in normalizar_texto(linea.descripcion)


def factor_linea(linea: LineaCruda, moneda: MonedaLeida, iva: EstadoIVA, uf_clp: float | None) -> float:
    """Por cuánto se multiplica la línea para quedar en CLP neto (USD no se convierte: 1)."""
    factor = uf_clp if moneda == "UF" and uf_clp else 1.0
    if iva == "incluido" and not _neta_por_rotulo(linea):
        factor /= FACTOR_IVA
    return factor


def _por(valor: float | None, factor: float) -> float | None:
    return None if valor is None else round(valor * factor, 2)


def escalar(linea: LineaCruda, factor: float) -> LineaCruda:
    """Una línea nueva con P.U. y total multiplicados (la cantidad no cambia)."""
    if factor == 1.0:
        return linea
    return linea.model_copy(update={"pu": _por(linea.pu, factor),
                                    "total": _por(linea.total, factor)})


def factor_partidas(moneda: MonedaLeida, iva: EstadoIVA, uf_clp: float | None) -> float:
    """El factor de una partida común (lo que se expone como `factor_aplicado`)."""
    factor = uf_clp if moneda == "UF" and uf_clp else 1.0
    return factor / FACTOR_IVA if iva == "incluido" else factor
