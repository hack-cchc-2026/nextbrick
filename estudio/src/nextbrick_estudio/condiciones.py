"""Paso 02 · Condiciones comerciales: lo que la cotización dice fuera de la tabla de precios.

Dos cotizaciones con el mismo monto no valen lo mismo si una excluye partidas, vence en 7 días o
pide 30 % de anticipo. Aquí se leen, SOLO con código, las celdas de notas u observaciones de la
planilla y el texto del PDF: plazo de ejecución, validez, forma de pago, anticipo, retención,
boleta de garantía, reajuste, IVA y exclusiones («no incluye…», «excluye…», «por cuenta del
mandante…»). La prosa que habla de obligaciones del mandante pero que ningún patrón entiende queda
en `exclusiones_texto` con `interpretado_por: "texto"`; solo esa la puede leer el modelo
(`condiciones_modelo`). Toda condición guarda su texto y su celda o página.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

from nextbrick_estudio.lectura import es_iva, leer_grillas
from nextbrick_estudio.modelos import (
    Condiciones, Dato, Exclusion, LineaCruda, Nota, Origen,
)
from nextbrick_estudio.normaliza import PartidaCatalogo
from nextbrick_estudio.numeros import a_numero, normalizar_texto, sin_tildes

logger = logging.getLogger("nextbrick.estudio.condiciones")

MIN_LARGO_NOTA = 6
DIAS_POR = {"dia": 1, "semana": 7, "mes": 30}
_NUM = r"(\d{1,4}(?:[.,]\d+)?)"
_PCT = r"(\d{1,2}(?:[.,]\d+)?)\s*%"
_UNIDAD_TIEMPO = r"(d[ií]as?|semanas?|mes(?:es)?)"
PLAZO = re.compile(rf"plazo(?:\s+de\s+(?:ejecuci[oó]n|obra|entrega|los\s+trabajos))?\b"
                   rf"[^.;\d]{{0,25}}?{_NUM}\s*{_UNIDAD_TIEMPO}", re.I)
VALIDEZ = re.compile(rf"validez(?:\s+de\s+la\s+(?:oferta|cotizaci[oó]n|propuesta))?\b"
                     rf"[^.;\d]{{0,20}}?{_NUM}\s*{_UNIDAD_TIEMPO}", re.I)
VALIDEZ_FECHA = re.compile(r"(?:validez|v[aá]lid[ao])[^.;\d]{0,30}?"
                           r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})",
                           re.I)
ANTICIPO = re.compile(rf"anticipo[^.;%\d]{{0,30}}?{_PCT}|{_PCT}\s*(?:de\s+)?anticipo", re.I)
SIN_ANTICIPO = re.compile(r"\bsin\s+anticipo|\bno\s+(?:se\s+)?(?:considera|contempla|requiere|"
                          r"incluye|pide)\s+anticipo", re.I)
RETENCION = re.compile(rf"retenci[oó]n(?:es)?[^.;%\d]{{0,30}}?{_PCT}", re.I)
GARANTIA = re.compile(rf"(?:boletas?|p[oó]liza)\s+de\s+garant[ií]a[^.;%\d]{{0,40}}?{_PCT}|"
                      rf"garant[ií]a\s+de\s+fiel\s+cumplimiento[^.;%\d]{{0,30}}?{_PCT}", re.I)
FORMA_PAGO = re.compile(r"(?:forma|condiciones?|modalidad)\s+de\s+pago\s*[:\-]?\s*([^.;\n]+)", re.I)
REAJUSTE_NINGUNO = re.compile(r"sin\s+reajuste|no\s+reajustable|precios?\s+fijos?|"
                              r"no\s+(?:se\s+)?reajusta", re.I)
REAJUSTE = re.compile(r"reajust\w*[^.;]{0,40}?\b(UF|IPC)\b|"
                      r"\b(?:valores|precios)\s+(?:expresados\s+)?"
                      r"en\s+(UF)\b|\b(UF|IPC)\b[^.;]{0,20}reajust", re.I)
IVA_SI = re.compile(r"\biva\s+incluido|\bincluye\s+(?:el\s+)?iva|\bcon\s+iva\b|"
                    r"\bvalores\s+brutos", re.I)
IVA_NO = re.compile(r"(?:m[aá]s|\+)\s*iva\b|\bno\s+incluye[n]?\s+(?:el\s+)?iva|\bsin\s+iva\b|"
                    r"\biva\s+no\s+incluido|\b(?:valores|precios)\s+netos", re.I)
# Exclusiones explícitas: el gatillo y lo que viene después, hasta el fin de la frase.
EXCLUYE = re.compile(r"(?:\bno\s+(?:se\s+)?(?:incluye[n]?|considera[n]?|contempla[n]?)|"
                     r"\bse\s+excluye[n]?|\bexcluye[n]?|\bexclusiones|\bquedan?\s+excluid[oa]s?|"
                     r"\b(?:son|ser[aá]n?)\s+por\s+cuenta\s+del\s+mandante|"
                     r"\bpor\s+cuenta\s+del\s+mandante|\bde\s+cargo\s+del\s+mandante)"
                     r"\s*[:\-]?\s*([^.;\n]*)", re.I)
# «X será(n) de cargo / por cuenta del mandante»: lo excluido va antes del gatillo.
A_CARGO_DE = re.compile(r"([^.;:\n]{4,120}?)\s+(?:ser[aá]n?|es|son|queda[n]?|corre[n]?)\s+"
                        r"(?:de\s+)?(?:por\s+)?(?:cuenta|cargo)\s+del\s+(?:mandante|cliente)", re.I)
# Prosa que habla de obligaciones del mandante: si ningún patrón la entiende, queda para el modelo.
PROSA_MANDANTE = re.compile(r"\b(?:mandante|cliente|inspecci[oó]n\s+t[eé]cnica|ito)\b", re.I)
PROSA_OBLIGACION = re.compile(r"\b(?:deber[aá]n?|ser[aá]n?|proveer[aá]n?|suministr\w+|"
                              r"entregar[aá]n?|"
                              r"coordin\w+|responsabilidad|cargo|cuenta|gestion\w+)\b", re.I)
_SEPARADOR_ITEMS = re.compile(r"\s*(?:,|\bni\b|/|\s-\s)\s*", re.I)
_PALABRAS_VACIAS = frozenset(
    "de del la las el los y a al en para por con sin no ni o u se su sus que otro otros otra "
    "otras todo toda todos todas cualquier incluye incluido incluida indicado indicada indicadas "
    "indicados obra obras trabajo trabajos".split())


# --- notas: el texto fuera de la tabla de precios -------------------------------------------

def _texto_celda(valor: object) -> str | None:
    if not isinstance(valor, str):
        return None
    texto = " ".join(valor.split())
    con_letras = re.search(r"[A-Za-zÁÉÍÓÚáéíóúñÑ]", texto)
    return texto if len(texto) >= MIN_LARGO_NOTA and con_letras else None


def notas_de_grillas(archivo: Path, filas_tabla: Iterable[tuple[str | None, int | None]]
                     ) -> tuple[Nota, ...]:
    """Celdas de texto de la planilla que no son líneas de la tabla de precios."""
    excluidas = set(filas_tabla)
    notas: list[Nota] = []
    for hoja, grilla in leer_grillas(archivo):
        for n, fila in enumerate(grilla, start=1):
            if (hoja, n) in excluidas:
                continue
            notas.extend(Nota(texto=t, origen=Origen(archivo=archivo.name, hoja=hoja, fila=n))
                         for t in (_texto_celda(v) for v in fila) if t)
    return tuple(notas)


def notas_de_pdf(archivo: Path) -> tuple[Nota, ...]:
    """Líneas de texto del PDF, con su página (hoja «página N») y su número de línea."""
    import pdfplumber

    notas: list[Nota] = []
    with pdfplumber.open(archivo) as pdf:
        for pagina, hoja_pdf in enumerate(pdf.pages, start=1):
            lineas = (hoja_pdf.extract_text() or "").splitlines()
            notas.extend(
                Nota(texto=t, origen=Origen(archivo=archivo.name, hoja=f"página {pagina}", fila=n))
                for n, t in enumerate((_texto_celda(l.lstrip("-•· ")) for l in lineas), start=1)
                if t)
    return tuple(notas)


# --- datos que saca el código -------------------------------------------------------------

def _numero(texto: str) -> float | None:
    return a_numero(texto.replace(".", ",") if re.fullmatch(r"\d+\.\d{1,2}", texto) else texto)


def _dias(numero: str, unidad: str) -> int | None:
    n = _numero(numero)
    clave = sin_tildes(unidad.lower())
    factor = next((f for u, f in DIAS_POR.items() if clave.startswith(u)), None)
    return round(n * factor) if n is not None and factor else None


def _primero(notas: Sequence[Nota], buscar) -> Dato | None:
    """El primer dato que `buscar(texto)` encuentra, con el texto y la celda de donde salió."""
    for nota in notas:
        valor = buscar(nota.texto)
        if valor is not None:
            return Dato(valor=valor, texto=nota.texto, origen=nota.origen)
    return None


def _plazo(texto: str) -> int | None:
    m = PLAZO.search(texto)
    if not m or re.search(r"pago", texto[max(0, m.start() - 12):m.end()], re.I):
        return None
    return _dias(m.group(1), m.group(2))


def _validez(texto: str) -> int | None:
    m = VALIDEZ.search(texto)
    return _dias(m.group(1), m.group(2)) if m else None


def _validez_hasta(texto: str) -> str | None:
    m = VALIDEZ_FECHA.search(texto)
    if not m:
        return None
    dia, mes, anio = (int(x) for x in m.groups())
    anio = anio + 2000 if anio < 100 else anio
    return f"{anio:04d}-{mes:02d}-{dia:02d}" if 1 <= mes <= 12 and 1 <= dia <= 31 else None


def _pct(patron: re.Pattern[str]):
    def buscar(texto: str) -> float | None:
        m = patron.search(texto)
        grupo = next((g for g in m.groups() if g), None) if m else None
        return _numero(grupo) if grupo else None
    return buscar


def _anticipo(texto: str) -> float | None:
    return 0.0 if SIN_ANTICIPO.search(texto) else _pct(ANTICIPO)(texto)


def _forma_pago(texto: str) -> str | None:
    m = FORMA_PAGO.search(texto)
    return m.group(1).strip(" :-") or None if m else None


def _reajuste(texto: str) -> str | None:
    if REAJUSTE_NINGUNO.search(texto):
        return "ninguno"
    m = REAJUSTE.search(texto)
    grupo = next((g for g in m.groups() if g), None) if m else None
    return grupo.upper() if grupo else None


def _iva(texto: str) -> bool | None:
    if IVA_NO.search(texto):
        return False
    return True if IVA_SI.search(texto) else None


def _iva_de_lineas(lineas: Sequence[LineaCruda]) -> Dato | None:
    """Una fila «IVA 19%» en la tabla: los precios son netos y el IVA va aparte."""
    linea = next((l for l in lineas if es_iva(l)), None)
    if linea is None:
        return None
    return Dato(valor=False, texto=f"IVA desglosado aparte: «{linea.descripcion}»",
                origen=linea.origen)


# --- exclusiones ---------------------------------------------------------------------------

def _items(texto: str) -> list[str]:
    partes = (p.strip(" :-–·").rstrip(" y") for p in _SEPARADOR_ITEMS.split(texto))
    return [p for p in partes if len(p) >= 4 and normalizar_texto(p) not in {"iva", "el iva"}]


def _exclusiones_de(nota: Nota) -> list[str]:
    textos = [m.group(1) for m in A_CARGO_DE.finditer(nota.texto)]
    textos += [m.group(1) for m in EXCLUYE.finditer(nota.texto)]
    return [item for t in textos for item in _items(t)]


def _tokens(texto: str) -> frozenset[str]:
    palabras = (p for p in normalizar_texto(texto).split()
                if p not in _PALABRAS_VACIAS and not p.replace(".", "").isdigit())
    return frozenset(re.sub(r"(es|s)$", "", p) if len(p) > 4 else p for p in palabras)


def partidas_de(texto: str, diccionario: Mapping[str, str],
                catalogo: Mapping[str, PartidaCatalogo]) -> tuple[str, ...]:
    """Códigos del catálogo que nombra el texto de una exclusión: un sinónimo o el nombre de la
    partida contenido en el texto, o al menos dos palabras de peso y la mitad del nombre."""
    t, tokens = normalizar_texto(texto), _tokens(texto)
    frases: dict[str, list[str]] = {c: [p.nombre] for c, p in catalogo.items()}
    for sinonimo, codigo in diccionario.items():
        if codigo in frases:
            frases = {**frases, codigo: [*frases[codigo], sinonimo]}
    calzan = []
    for codigo, nombres in frases.items():
        for nombre in nombres:
            n, s = normalizar_texto(nombre), _tokens(nombre)
            comunes = len(tokens & s)
            if (len(s) >= 2 and n and n in t) or (comunes >= 2 and comunes / max(len(s), 1) >= 0.5):
                calzan.append(codigo)
                break
    return tuple(calzan)


def _es_prosa_pendiente(nota: Nota) -> bool:
    return bool(PROSA_MANDANTE.search(nota.texto) and PROSA_OBLIGACION.search(nota.texto))


# --- todo junto ----------------------------------------------------------------------------

def extraer(notas: Sequence[Nota], lineas: Sequence[LineaCruda] = (),
            diccionario: Mapping[str, str] | None = None,
            catalogo: Mapping[str, PartidaCatalogo] | None = None) -> Condiciones:
    """Las condiciones que el código entiende en las notas. Puro: no lee archivos ni llama al
    modelo. `diccionario` y `catalogo` sirven para saber qué partidas nombra cada exclusión."""
    exclusiones: list[Exclusion] = []
    pendientes: list[Nota] = []
    for nota in notas:
        items = _exclusiones_de(nota)
        exclusiones += [Exclusion(texto=i, origen=nota.origen,
                                  codigos=partidas_de(i, diccionario or {}, catalogo or {}))
                        for i in items]
        if not items and _es_prosa_pendiente(nota):
            pendientes.append(nota)
    return Condiciones(
        plazo_dias=_primero(notas, _plazo),
        validez_dias=_primero(notas, _validez),
        validez_hasta=_primero(notas, _validez_hasta),
        forma_pago=_primero(notas, _forma_pago),
        anticipo_pct=_primero(notas, _anticipo),
        retencion_pct=_primero(notas, _pct(RETENCION)),
        garantia_pct=_primero(notas, _pct(GARANTIA)),
        reajuste=_primero(notas, _reajuste),
        iva_incluido=_primero(notas, _iva) or _iva_de_lineas(lineas),
        exclusiones=tuple(exclusiones),
        exclusiones_texto=tuple(pendientes),
        interpretado_por="texto" if pendientes else ("codigo" if exclusiones else None),
    )


def leer_condiciones(archivo: Path, lineas: Sequence[LineaCruda],
                     diccionario: Mapping[str, str] | None = None,
                     catalogo: Mapping[str, PartidaCatalogo] | None = None) -> Condiciones:
    """Lee las notas del archivo (Excel, CSV o PDF) y extrae sus condiciones. Nunca lanza: si el
    archivo no se deja leer, devuelve condiciones vacías (la tabla de precios ya se leyó)."""
    try:
        if archivo.suffix.lower() == ".pdf":
            notas = notas_de_pdf(archivo)
        else:
            notas = notas_de_grillas(archivo, ((l.origen.hoja, l.origen.fila) for l in lineas))
    except Exception:  # noqa: BLE001 - un archivo raro no debe botar la lectura de precios
        logger.warning("No se pudieron leer las notas de %s", archivo.name, exc_info=True)
        return Condiciones()
    return extraer(notas, lineas, diccionario, catalogo)
