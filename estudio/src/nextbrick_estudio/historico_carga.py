"""Convierte las filas de un histórico subido en precios y fichas listos para guardar.

Precios: solo código, sin modelo (son datos crudos de la empresa). Cada descripción pasa por
la normalización del motor sin proponedor (`normaliza`: código declarado, sinónimos semilla y
aprendidos, y nombres del catálogo) y se lleva a UF. Lo que no se puede
cargar con seguridad vuelve como «fila dudosa» con su motivo; nunca se fuerza un código.
Proveedores: una fila por contrato cerrado (RUT, obra, aumento de obra %, atraso en días) y,
si se conoce, el PPC. Solo se guardan RUT y razón social de la empresa: otras columnas
(contactos, correos, teléfonos) se ignoran.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from nextbrick_estudio import historico_lectura as hl
from nextbrick_estudio.historico_almacen import PrecioCargado, ProveedorCargado
from nextbrick_estudio.historicos import registros_de
from nextbrick_estudio.lectura import Grilla
from nextbrick_estudio.modelos import Contrato, LineaCruda, Origen, TipoLinea, ValorUF
from nextbrick_estudio.normaliza import Catalogo, normalizar_linea
from nextbrick_estudio.numeros import mediana, normalizar_texto, normalizar_unidad
from nextbrick_estudio.uf_historica import UFEnFecha

MAX_DUDOSAS_EN_RESPUESTA = 100
MOTIVO_SIN_CODIGO = ("Sin código: corrígelo o agrega el sinónimo (columna «código» o el nombre "
                     "del catálogo).")
FACTOR_PRECIO_SOSPECHOSO = 5.0  # 5 veces sobre o bajo la mediana conocida: ¿moneda equivocada?
MAX_PPC_SEMANAS = 520


@dataclass(frozen=True)
class Dudosa:
    fila: int
    hoja: str | None
    texto: str | None
    motivo: str
    codigo_sugerido: str | None = None

    def json(self) -> dict[str, Any]:
        return {"fila": self.fila, "hoja": self.hoja, "texto": self.texto, "motivo": self.motivo,
                "codigo_sugerido": self.codigo_sugerido}


@dataclass(frozen=True)
class Lectura:
    filas_leidas: int
    cargadas: tuple[Any, ...]
    dudosas: tuple[Dudosa, ...] = field(default_factory=tuple)

    def dudosas_json(self) -> list[dict[str, Any]]:
        return [d.json() for d in self.dudosas[:MAX_DUDOSAS_EN_RESPUESTA]]


# --- encabezados ----------------------------------------------------------

_PRECIO = ("precio", "unitario", "p u", "valor unit")


def campo_precios(encabezado: str) -> str | None:
    crudo = encabezado.lower()
    h = normalizar_texto(encabezado)
    palabras = h.split()
    if "rut" in palabras:
        return "rut"
    if h.startswith("fecha"):
        return "fecha"
    if h.startswith("region") or h == "reg":
        return "region"
    if h in {"codigo", "cod", "codigo nb", "codigo nextbrick", "codigo partida"}:
        return "codigo"
    if h in {"unidad", "un", "ud", "unid", "u", "und"}:
        return "unidad"
    if h == "moneda":
        return "moneda"
    if h == "pu" or any(k in h for k in _PRECIO):
        if "uf" in palabras:
            return "precio_uf"
        if "$" in crudo or "clp" in palabras or "pesos" in palabras:
            return "precio_clp"
        return "precio"
    if any(k in h for k in ("descrip", "partida", "glosa", "detalle", "item")):
        return "descripcion"
    if h.startswith("obra") or h == "proyecto":
        return "obra"
    return None


def campo_proveedores(encabezado: str) -> str | None:
    h = normalizar_texto(encabezado)
    palabras = h.split()
    if "rut" in palabras:
        return "rut"
    if "aumento" in h:
        return "aumento"
    if "readjudic" in h:
        return "readjudicada"
    if "atraso" in h:
        return "atraso"
    if "ppc" in palabras or "plan cumplido" in h:
        return "ppc"
    if "semana" in h:
        return "semanas"
    if h.startswith("obra") or h.startswith("contrato") or h == "proyecto":
        return "obra"
    if any(k in h for k in ("razon social", "nombre", "proveedor", "subcontratista", "empresa")):
        return "nombre"
    return None


def _primera_tabla(hojas: Sequence[tuple[str | None, Grilla]], clasificar: hl.Clasificador,
                   requeridas: tuple[frozenset[str], ...],
                   mensaje: str) -> tuple[str | None, Grilla, int, hl.Columnas]:
    for hoja, grilla in hojas:
        encontrado = hl.buscar_encabezado(grilla, clasificar, requeridas)
        if encontrado:
            return hoja, grilla, encontrado[0], encontrado[1]
    raise hl.HistoricoIlegible(mensaje)


def _filas(grilla: Grilla, n_encabezado: int) -> list[tuple[int, tuple[object, ...]]]:
    filas = [(n + 1, f) for n, f in enumerate(grilla) if n > n_encabezado and not hl.fila_vacia(f)]
    if len(filas) > hl.MAX_FILAS:
        raise hl.HistoricoInvalido(
            f"El archivo trae {len(filas)} filas; el máximo por carga es {hl.MAX_FILAS}.")
    return filas


# --- precios --------------------------------------------------------------

@dataclass(frozen=True)
class ContextoPrecios:
    """Lo que la lectura necesita del motor."""

    catalogo: Catalogo
    diccionario: Mapping[str, str]
    referencia: Sequence[Any]  # RegistroPrecio vigentes: para detectar monedas equivocadas
    uf: ValorUF
    confianza_minima: float
    archivo: str
    hoy: Callable[[], date] = date.today
    uf_en: Callable[[date], UFEnFecha] | None = None  # UF por fecha; sin ella, la del día


def _precio_uf(fila: tuple[object, ...], cols: hl.Columnas, ctx: ContextoPrecios,
               fecha: date) -> tuple[float | None, bool]:
    """(precio en UF, si la UF usada es aproximada: la del día y no la de la fecha).

    Sin precio válido: (None, False).
    """
    en_uf = hl.numero(hl.celda(fila, cols, "precio_uf"))
    if en_uf is not None:
        return (en_uf, False) if en_uf > 0 else (None, False)
    moneda = normalizar_texto(str(hl.celda(fila, cols, "moneda") or ""))
    clp = hl.numero(hl.celda(fila, cols, "precio_clp"))
    generico = hl.numero(hl.celda(fila, cols, "precio"))
    if clp is None and generico is not None and moneda == "uf":
        return (generico, False) if generico > 0 else (None, False)
    pesos = clp if clp is not None else generico
    if pesos is None or pesos <= 0:
        return None, False
    if ctx.uf_en is None:
        return round(pesos / ctx.uf.valor_clp, 6), True
    en_fecha = ctx.uf_en(fecha)
    return round(pesos / en_fecha.valor.valor_clp, 6), en_fecha.aproximada


def _sospechoso(codigo: str, region: str, precio: float, referencia: Sequence[Any]) -> bool:
    previos = registros_de(referencia, codigo, region) or tuple(
        r for r in referencia if r.codigo == codigo)
    med = mediana(r.precio_uf for r in previos)
    return bool(med) and not (med / FACTOR_PRECIO_SOSPECHOSO <= precio
                              <= med * FACTOR_PRECIO_SOSPECHOSO)


def _fila_precio(n: int, hoja: str | None, fila: tuple[object, ...], cols: hl.Columnas,
                 ctx: ContextoPrecios) -> PrecioCargado | Dudosa:
    descripcion = hl.texto(hl.celda(fila, cols, "descripcion"))
    declarado = hl.texto(hl.celda(fila, cols, "codigo"))
    mostrar = descripcion or declarado

    def dudosa(motivo: str, sugerido: str | None = None) -> Dudosa:
        return Dudosa(fila=n, hoja=hoja, texto=mostrar, motivo=motivo, codigo_sugerido=sugerido)

    fecha = hl.a_fecha(hl.celda(fila, cols, "fecha"))
    if fecha is None:
        return dudosa("Fecha ilegible o vacía (usa AAAA-MM-DD o DD-MM-AAAA).")
    if fecha < hl.FECHA_MINIMA or fecha > ctx.hoy():
        return dudosa(f"Fecha fuera de rango ({fecha.isoformat()}).")
    region = hl.a_region(hl.celda(fila, cols, "region"))
    if region is None:
        return dudosa("Región no reconocida (usa el número, p. ej. 07, o el nombre).")
    precio, aproximada = _precio_uf(fila, cols, ctx, fecha)
    if precio is None:
        return dudosa("Sin precio unitario válido (mayor que cero).")
    unidad_fila = hl.celda(fila, cols, "unidad")
    unidad = normalizar_unidad(unidad_fila)
    if unidad_fila is not None and unidad is None:
        return dudosa(f"Unidad no reconocida ({unidad_fila}).")
    cruda = LineaCruda(descripcion=descripcion or declarado or "", unidad=unidad, cantidad=None,
                       pu=None, total=None, tipo=TipoLinea.PARTIDA,
                       origen=Origen(archivo=ctx.archivo, hoja=hoja, fila=n),
                       codigo_declarado=(declarado or "").upper() or None)
    linea = normalizar_linea(cruda, ctx.diccionario, ctx.catalogo, None, ctx.confianza_minima)
    if linea.dudosa or linea.codigo is None:
        return dudosa(MOTIVO_SIN_CODIGO, linea.codigo)
    esperada = ctx.catalogo[linea.codigo].unidad
    if unidad is not None and unidad != esperada:
        return dudosa(f"La unidad {unidad} no calza con la del código {linea.codigo} "
                      f"({esperada}).", linea.codigo)
    if _sospechoso(linea.codigo, region, precio, ctx.referencia):
        return dudosa(f"Precio {precio:.4f} UF muy lejos de lo conocido para {linea.codigo}: "
                      "¿pesos y UF confundidos?", linea.codigo)
    obra = hl.texto(hl.celda(fila, cols, "obra")) or f"Contrato de {fecha.isoformat()}"
    rut = hl.normalizar_rut(hl.celda(fila, cols, "rut"))
    return PrecioCargado(codigo=linea.codigo, region=region, fecha=fecha.isoformat(),
                         precio_uf=round(precio, 6), unidad=esperada, obra=obra[:120],
                         rut_proveedor=rut, uf_aproximada=aproximada, archivo=ctx.archivo)


def leer_precios(hojas: Sequence[tuple[str | None, Grilla]], ctx: ContextoPrecios) -> Lectura:
    hoja, grilla, n_enc, cols = _primera_tabla(
        hojas, campo_precios,
        (frozenset({"fecha"}), frozenset({"region"}), frozenset({"descripcion", "codigo"}),
         frozenset({"precio", "precio_uf", "precio_clp"})),
        "No se encontró el encabezado: el archivo necesita columnas fecha, región, descripción "
        "(o código) y precio unitario.")
    filas = _filas(grilla, n_enc)
    resultados = [_fila_precio(n, hoja, f, cols, ctx) for n, f in filas]
    return Lectura(filas_leidas=len(filas),
                   cargadas=tuple(r for r in resultados if isinstance(r, PrecioCargado)),
                   dudosas=tuple(r for r in resultados if isinstance(r, Dudosa)))


# --- proveedores ----------------------------------------------------------

def _fila_proveedor(n: int, hoja: str | None, fila: tuple[object, ...], cols: hl.Columnas,
                    conocidos: frozenset[str]) -> tuple[str, str | None, Contrato | None,
                                                        float | None, int | None] | Dudosa:
    crudo = hl.texto(hl.celda(fila, cols, "rut"))
    nombre = hl.texto(hl.celda(fila, cols, "nombre"))

    def dudosa(motivo: str) -> Dudosa:
        return Dudosa(fila=n, hoja=hoja, texto=nombre or crudo, motivo=motivo)

    rut = hl.normalizar_rut(crudo)
    if rut is None:
        return dudosa("RUT vacío o con formato inválido (usa 76.123.456-0).")
    if not hl.rut_valido(rut) and rut not in conocidos:
        return dudosa(f"El dígito verificador del RUT {rut} no calza.")
    aumento = hl.numero(hl.celda(fila, cols, "aumento"))
    atraso = hl.numero(hl.celda(fila, cols, "atraso"))
    ppc = hl.numero(hl.celda(fila, cols, "ppc"))
    semanas = hl.numero(hl.celda(fila, cols, "semanas"))
    if ppc is not None and not 0 <= ppc <= 100:
        return dudosa(f"PPC fuera de rango ({ppc}); va entre 0 y 100 %.")
    if aumento is not None and not -100 < aumento <= 500:
        return dudosa(f"Aumento de obra fuera de rango ({aumento} %).")
    if atraso is not None and not 0 <= atraso <= 3650:
        return dudosa(f"Atraso fuera de rango ({atraso} días).")
    if semanas is not None and not 0 < semanas <= MAX_PPC_SEMANAS:
        semanas = None
    readjudicada = _si_no(hl.celda(fila, cols, "readjudicada"))
    contrato = None
    obra = hl.texto(hl.celda(fila, cols, "obra")) or f"Contrato fila {n}"
    if aumento is not None or atraso is not None:
        contrato = Contrato(obra=obra[:120], aumento_pct=aumento or 0.0,
                            atraso_dias=int(round(atraso or 0)), readjudicada=readjudicada)
    elif readjudicada is not None:  # solo la adjudicación (datos públicos): sin aumento ni atraso
        contrato = Contrato(obra=obra[:120], aumento_pct=0.0, atraso_dias=0,
                            readjudicada=readjudicada, solo_adjudicacion=True)
    if contrato is None and ppc is None:
        return dudosa("La fila no trae contrato (aumento, atraso o readjudicada) ni PPC.")
    return rut, (nombre or "")[:120] or None, contrato, ppc, int(semanas) if semanas else None


_SI = frozenset({"si", "s", "x", "1", "true", "verdadero", "readjudicada"})
_NO = frozenset({"no", "n", "0", "false", "falso"})


def _si_no(valor: object) -> bool | None:
    """«sí»/«no» (o 1/0) de la columna readjudicada; None si viene vacía o no se entiende."""
    texto = normalizar_texto(str(valor)) if valor is not None else ""
    return True if texto in _SI else False if texto in _NO else None


def _agrupar(filas: Sequence[tuple[str, str | None, Contrato | None, float | None, int | None]],
             archivo: str) -> tuple[ProveedorCargado, ...]:
    por_rut: dict[str, list[tuple[str | None, Contrato | None, float | None, int | None]]] = {}
    for rut, *resto in filas:
        por_rut = {**por_rut, rut: [*por_rut.get(rut, []), tuple(resto)]}  # type: ignore[list-item]
    proveedores = []
    for rut, items in por_rut.items():
        ppcs = [(p, s) for _, _, p, s in items if p is not None]
        semanas = sum(s for _, s in ppcs if s) or None
        ppc = None
        if ppcs:
            pesos = [s or 1 for _, s in ppcs]
            ppc = round(sum(p * w for (p, _), w in zip(ppcs, pesos)) / sum(pesos), 1)
        proveedores.append(ProveedorCargado(
            rut=rut, nombre=next((n for n, *_ in items if n), None), ppc=ppc, semanas=semanas,
            contratos=tuple(c for _, c, _, _ in items if c is not None), archivo=archivo))
    return tuple(proveedores)


def leer_proveedores(hojas: Sequence[tuple[str | None, Grilla]], archivo: str,
                     conocidos: frozenset[str]) -> Lectura:
    hoja, grilla, n_enc, cols = _primera_tabla(
        hojas, campo_proveedores,
        (frozenset({"rut"}), frozenset({"aumento", "atraso", "ppc", "readjudicada"})),
        "No se encontró el encabezado: el archivo necesita columnas RUT y al menos una de "
        "aumento de obra, atraso, PPC o readjudicada.")
    filas = _filas(grilla, n_enc)
    resultados = [_fila_proveedor(n, hoja, f, cols, conocidos) for n, f in filas]
    validas = [r for r in resultados if not isinstance(r, Dudosa)]
    return Lectura(filas_leidas=len(filas), cargadas=_agrupar(validas, archivo),
                   dudosas=tuple(r for r in resultados if isinstance(r, Dudosa)))
