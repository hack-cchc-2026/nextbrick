"""Licitaciones creadas sin catálogo: código local por partida y emparejamiento de las ofertas.

Una licitación real llega con el itemizado del mandante, no con nuestro catálogo: casi ninguna
partida calza con un código Brickies y, sin código, nada se compara entre oferentes. Por eso:

1. Al crear una licitación cuyo itemizado no calza con el catálogo (menos de la mitad de sus
   partidas con código Brickies), cada partida que quedó dudosa y SIN candidato del catálogo
   recibe un código local estable de la licitación (`NB-LOC-<id corto>-NNN`). Las que
   tienen candidato siguen dudosas como antes: una persona puede confirmar el código Brickies
   (con histórico de precios). El catálogo local es el propio itemizado (`catalogo_local`).
2. Al subir una cotización, cada línea dudosa se empareja con una partida local: primero por
   número de ítem igual al del itemizado (con un parecido mínimo de descripción como resguardo)
   y después por parecido de la descripción, con umbral alto, misma unidad y mismas medidas.
   Cada partida local se usa una vez por oferta; las descripciones repetidas del itemizado se
   reparten por orden de aparición (como `desambiguar`). Bajo el umbral, la línea queda dudosa.
   Cada línea emparejada lleva su evidencia (`Linea.emparejada`) y los hallazgos la citan.

Solo código, sin modelo. Una licitación cuyo itemizado calza con el catálogo no tiene partidas
locales: aquí no cambia nada (la demo tampoco).
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher

from nextbrick_estudio.modelos import (
    Alerta, Cotizacion, Emparejamiento, Fuente, Linea, Metodo, TipoAlerta, TipoLinea,
)
from nextbrick_estudio.numeros import normalizar_texto

PREFIJO_LOCAL = "NB-LOC-"
FRACCION_CATALOGO = 0.5  # desde esta fracción de partidas con código Brickies, no hay locales
PARECIDO_MINIMO = 0.85  # parecido de descripción para emparejar sin número de ítem
PARECIDO_MINIMO_ITEM = 0.5  # con número de ítem igual: resguardo contra numeraciones propias
EMPATE = 0.02  # dos partidas distintas a menos de esto: ambiguo, la línea queda dudosa
MAX_CANDIDATOS = 25  # partidas por línea a las que se les calcula el parecido
MIN_LARGO_PALABRA = 3
CONFIANZA_ITEM = 1.0
_NUMEROS = re.compile(r"\d+(?:\.\d+)?")
_PALABRAS = re.compile(r"[a-z0-9=.]+")
TIPOS_EMPAREJABLES = (TipoLinea.PARTIDA, TipoLinea.GLOBAL)
TIPOS_CON_EVIDENCIA = frozenset({TipoAlerta.CANTIDAD_BAJA, TipoAlerta.CANTIDAD_ALTA,
                                 TipoAlerta.GLOBAL, TipoAlerta.PRECIO})
TEXTO_EVIDENCIA = {
    "item": ("Emparejada con la partida de la fila {fila} del itemizado («{texto}») por el número "
             "de ítem {item} (parecido de la descripción {parecido:.2f})"),
    "descripcion": ("Emparejada con la partida de la fila {fila} del itemizado («{texto}») por "
                    "parecido de la descripción {parecido:.2f} (umbral {umbral:.2f})"),
}
LARGO_CITA = 80


def es_local(codigo: str | None) -> bool:
    return bool(codigo) and codigo.startswith(PREFIJO_LOCAL)


# --- 1. código local para las partidas del itemizado sin candidato ---------------------------


def _id_corto(licitacion_id: str) -> str:
    """El sufijo aleatorio del id (`nuevo_id`), o lo que haya al final si no lo trae."""
    return licitacion_id.rsplit("-", 1)[-1][:8].upper() or "LIC"


def _sin_candidato(l: Linea) -> bool:
    return l.dudosa and l.codigo is None and l.cruda.tipo in TIPOS_EMPAREJABLES


def sin_catalogo(lineas: Sequence[Linea]) -> bool:
    """El itemizado no viene con nuestro catálogo: menos de la mitad de sus partidas calzó con
    un código Brickies. Si calza la mayoría, sus pocas dudosas siguen esperando a una persona
    como siempre (la licitación se comporta igual que antes)."""
    partidas = [l for l in lineas if l.cruda.tipo in TIPOS_EMPAREJABLES]
    con_codigo = sum(1 for l in partidas if l.comparable)
    return bool(partidas) and con_codigo < FRACCION_CATALOGO * len(partidas)


def con_codigos_locales(lineas: Sequence[Linea], licitacion_id: str) -> tuple[Linea, ...]:
    """En un itemizado sin catálogo (`sin_catalogo`), las partidas dudosas sin candidato del
    catálogo con un código local estable y ya comparables. Las demás quedan tal cual (devuelve
    líneas nuevas, no toca las recibidas)."""
    n = sum(1 for l in lineas if _sin_candidato(l))
    if not n or not sin_catalogo(lineas):
        return tuple(lineas)
    ancho, base = max(3, len(str(n))), f"{PREFIJO_LOCAL}{_id_corto(licitacion_id)}-"
    contador = iter(range(1, n + 1))
    return tuple(
        l.model_copy(update={"codigo": f"{base}{next(contador):0{ancho}d}", "dudosa": False,
                             "metodo": Metodo.CATALOGO_LOCAL, "confianza": 1.0})
        if _sin_candidato(l) else l
        for l in lineas)


def catalogo_local(itemizado: Iterable[Linea]) -> tuple[Linea, ...]:
    """Las partidas locales del itemizado (descripción, unidad, cantidad e ítem), en orden."""
    return tuple(l for l in itemizado if es_local(l.codigo) and not l.dudosa)


def nombres_locales(itemizado: Iterable[Linea]) -> dict[str, str]:
    """Código local → descripción del itemizado (hace de nombre de la partida)."""
    return {l.codigo: l.cruda.descripcion for l in catalogo_local(itemizado) if l.codigo}


# --- 2. emparejar las líneas de una oferta ---------------------------------------------------


@dataclass(frozen=True)
class _Partida:
    orden: int
    linea: Linea
    texto: str
    medidas: frozenset[str]
    palabras: frozenset[str]
    items: frozenset[str]


def _clave_item(valor: str | None) -> str | None:
    if not valor:
        return None
    clave = re.sub(r"\s+", "", str(valor)).lower().rstrip(".")
    return clave or None


def _items(l: Linea) -> frozenset[str]:
    return frozenset(c for c in (_clave_item(l.cruda.item), _clave_item(l.cruda.codigo_declarado))
                     if c)


def _palabras(texto: str) -> frozenset[str]:
    return frozenset(p for p in _PALABRAS.findall(texto) if len(p) >= MIN_LARGO_PALABRA)


def _partida(orden: int, l: Linea) -> _Partida:
    texto = normalizar_texto(l.cruda.descripcion)
    return _Partida(orden, l, texto, frozenset(_NUMEROS.findall(texto)), _palabras(texto),
                    _items(l))


class _Indice:
    """Búsqueda de partidas locales por texto exacto, número de ítem y palabras compartidas
    (así una oferta de 2.000 líneas no compara contra las 2.000 partidas)."""

    def __init__(self, partidas: Sequence[_Partida]) -> None:
        self.partidas = partidas
        self.por_texto: dict[str, list[_Partida]] = {}
        self.por_item: dict[str, list[_Partida]] = {}
        self.por_palabra: dict[str, list[_Partida]] = {}
        for p in partidas:
            self.por_texto.setdefault(p.texto, []).append(p)
            for item in p.items:
                self.por_item.setdefault(item, []).append(p)
            for palabra in p.palabras:
                self.por_palabra.setdefault(palabra, []).append(p)
        self.max_lista = max(50, len(partidas) // 5)

    def candidatas(self, texto: str, palabras: frozenset[str]) -> list[_Partida]:
        exactas = self.por_texto.get(texto, [])
        listas = [self.por_palabra[p] for p in palabras if p in self.por_palabra]
        raras = [l for l in listas if len(l) <= self.max_lista] or listas
        conteo: Counter[int] = Counter(p.orden for lista in raras for p in lista)
        mejores = [self.partidas[o] for o, _ in conteo.most_common(MAX_CANDIDATOS)]
        return [*exactas, *(p for p in mejores if p.texto != texto)]


def _unidad_compatible(a: str | None, b: str | None) -> bool:
    return a is None or b is None or a == b


def _medidas_compatibles(a: frozenset[str], b: frozenset[str]) -> bool:
    return not a or not b or a == b


def _parecido(a: str, b: str) -> float:
    if a == b:
        return 1.0
    m = SequenceMatcher(None, a, b, autojunk=False)
    return m.ratio() if m.real_quick_ratio() >= PARECIDO_MINIMO_ITEM else 0.0


def _compatible(l: Linea, medidas: frozenset[str], p: _Partida) -> bool:
    return (_unidad_compatible(l.unidad, p.linea.unidad)
            and _medidas_compatibles(medidas, p.medidas))


def _por_item(l: Linea, texto: str, medidas: frozenset[str], indice: _Indice,
              usadas: set[str]) -> tuple[_Partida, float, str] | None:
    for item in sorted(_items(l)):
        candidatas = [p for p in indice.por_item.get(item, []) if p.linea.codigo not in usadas]
        if len(indice.por_item.get(item, [])) != 1 or not candidatas:
            continue  # ítem repetido en el itemizado: no identifica una partida
        p = candidatas[0]
        parecido = _parecido(texto, p.texto)
        if parecido >= PARECIDO_MINIMO_ITEM and _compatible(l, medidas, p):
            return p, parecido, item
    return None


def _por_descripcion(l: Linea, texto: str, medidas: frozenset[str], indice: _Indice,
                     usadas: set[str]) -> tuple[_Partida, float] | None:
    puntajes = sorted(
        ((_parecido(texto, p.texto), p) for p in indice.candidatas(texto, _palabras(texto))
         if p.linea.codigo not in usadas and _compatible(l, medidas, p)),
        key=lambda x: (-x[0], x[1].orden))
    if not puntajes or puntajes[0][0] < PARECIDO_MINIMO:
        return None
    mejor, p = puntajes[0]
    rival = next((s for s, q in puntajes[1:] if q.texto != p.texto), None)
    if rival is not None and mejor - rival < EMPATE:
        return None  # dos partidas distintas igual de parecidas: lo decide una persona
    return p, mejor


def _emparejada(l: Linea, p: _Partida, parecido: float, via: str,
                item: str | None) -> Linea:
    evidencia = Emparejamiento(via=via, parecido=round(parecido, 3),
                               fila_itemizado=p.linea.cruda.origen.fila,
                               texto_itemizado=p.linea.cruda.descripcion, item=item)
    return l.model_copy(update={
        "codigo": p.linea.codigo, "dudosa": False, "metodo": Metodo.EMPAREJADA,
        "unidad": l.unidad or p.linea.unidad, "emparejada": evidencia,
        "confianza": CONFIANZA_ITEM if via == "item" else round(parecido, 3)})


def _emparejar_linea(l: Linea, indice: _Indice, usadas: set[str]) -> Linea:
    if not l.dudosa or l.cruda.tipo not in TIPOS_EMPAREJABLES:
        return l
    texto = normalizar_texto(l.cruda.descripcion)
    medidas = frozenset(_NUMEROS.findall(texto))
    por_item = _por_item(l, texto, medidas, indice, usadas)
    if por_item is not None:
        p, parecido, item = por_item
        usadas.add(p.linea.codigo or "")
        return _emparejada(l, p, parecido, "item", item)
    por_texto = _por_descripcion(l, texto, medidas, indice, usadas)
    if por_texto is None:
        return l
    p, parecido = por_texto
    usadas.add(p.linea.codigo or "")
    return _emparejada(l, p, parecido, "descripcion", None)


def emparejar(cot: Cotizacion, itemizado: Sequence[Linea]) -> Cotizacion:
    """La cotización con sus líneas dudosas emparejadas a las partidas locales del itemizado.
    Sin partidas locales (licitación con catálogo o demo), la misma cotización."""
    locales = catalogo_local(itemizado)
    if not locales or not any(l.dudosa for l in cot.lineas):
        return cot
    indice = _Indice(tuple(_partida(i, l) for i, l in enumerate(locales)))
    usadas: set[str] = {l.codigo for l in cot.lineas if es_local(l.codigo) and not l.dudosa}
    lineas = tuple(_emparejar_linea(l, indice, usadas) for l in cot.lineas)
    return cot if lineas == cot.lineas else cot.model_copy(update={"lineas": lineas})


# --- 3. los hallazgos citan la evidencia -----------------------------------------------------


def _cita(texto: str) -> str:
    return texto if len(texto) <= LARGO_CITA else texto[:LARGO_CITA - 1].rstrip() + "…"


def fuente_evidencia(e: Emparejamiento) -> Fuente:
    return Fuente(texto=TEXTO_EVIDENCIA[e.via].format(
        fila=e.fila_itemizado, texto=_cita(e.texto_itemizado), item=e.item,
        parecido=e.parecido, umbral=PARECIDO_MINIMO))


def _evidencias(cots: Sequence[Cotizacion]) -> Mapping[tuple[str, str], Emparejamiento]:
    return {(c.oferente, l.codigo): l.emparejada for c in cots for l in c.lineas
            if l.emparejada is not None and l.codigo and l.comparable}


def con_evidencia(alertas: Sequence[Alerta], cots: Sequence[Cotizacion]) -> tuple[Alerta, ...]:
    """Los hallazgos sobre una línea emparejada suman su evidencia a las fuentes. Sin líneas
    emparejadas, los mismos hallazgos."""
    evidencias = _evidencias(cots)
    if not evidencias:
        return tuple(alertas)
    return tuple(
        a.model_copy(update={"fuentes": (*a.fuentes, fuente_evidencia(e))})
        if a.tipo in TIPOS_CON_EVIDENCIA and a.codigo
        and (e := evidencias.get((a.oferente, a.codigo))) is not None else a
        for a in alertas)
