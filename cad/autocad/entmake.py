"""Del DXF del motor a AutoLISP: cada entidad se vuelve una lista para `entmake`.

AutoCAD para Mac no tiene COM ni .NET; AutoLISP es su única puerta. En vez de enseñarle a
AutoLISP a leer JSON, el puente le manda el dibujo ya escrito como código: un programa con
**una forma por línea** que `nextbrick.lsp` lee con `read` y evalúa con `eval`. No se usa `load`:
con SECURELOAD activo (lo normal en un Mac) AutoCAD pide confirmación por cada archivo que no
esté en una carpeta de confianza, y eso sería un cuadro de diálogo por respuesta.

El programa solo llama funciones `nb:` de una lista blanca que define nextbrick.lsp:

    (nb:inicio "<id>" zona)                     encuadra la zona y borra lo NB-* anterior
    (nb:superponer "<id>" zona)                 encuadra y borra solo la capa NB-DEMO (la lámina queda)
    (nb:capa "NB-LOTE" 7 50 "descripción")      crea o corrige una capa
    (nb:tabla '((0 . "LTYPE") ...))             tipo de línea o estilo de texto, si falta
    (nb:estilo-cota '((0 . "DIMSTYLE") ...) "NB-TEXTO")
    (nb:e '((0 . "LWPOLYLINE") ...) "vivienda" nil)   entidad, etiqueta, alternativa
    (nb:detalle "texto")                        un renglón del detalle (lo que imprime NBDETALLE)
    (nb:fin '(("clave" . "valor") ...))         estado, grupo de la vivienda, zoom, mensajes
    (nb:error "mensaje")                        el motor no pudo: el dibujo no cambia

Diferencias entre un DXF y una lista de `entmake` que este módulo resuelve:
- en el DXF un punto son tres etiquetas (10, 20, 30); en AutoLISP es una sola: (10 x y z);
- los ángulos van en grados en el DXF y en radianes en AutoLISP;
- los identificadores (5, 330, 340…) son del documento de ezdxf y no existen en AutoCAD;
- una COTA trae su bloque ya dibujado por ezdxf: AutoCAD lo regenera solo, así que se omite
  (código 2) y ese dibujo queda como alternativa si `entmake` la rechazara;
- el texto de un MTEXT va en trozos de a lo más 250 caracteres (códigos 3 y 1).

Todo el texto sale en ASCII: lo que no es ASCII va como \\U+XXXX, que el lector de AutoLISP
convierte en la letra (probado en AutoCAD 2027 para Mac), así el archivo no depende de la
codificación con que AutoCAD lo abra.

Este módulo no conoce el motor: solo ezdxf y texto.
"""

from __future__ import annotations

import math
import unicodedata
from typing import Any, Iterable, Sequence

from ezdxf.document import Drawing
from ezdxf.lldxf.tagwriter import TagCollector

Par = tuple[int, Any]

# funciones que puede traer una respuesta (nextbrick.lsp evalúa solo estas)
PERMITIDAS = ("nb:inicio", "nb:capa", "nb:tabla", "nb:estilo-cota", "nb:e", "nb:detalle", "nb:fin", "nb:error",
              "nb:mensaje", "nb:superponer")

# --------------------------------------------------------------------------- valores AutoLISP


def texto_lisp(s: object) -> str:
    """Literal de texto AutoLISP en ASCII puro (comillas y barras escapadas, el resto como \\U+XXXX)."""
    out = ['"']
    for ch in str(s):
        o = ord(ch)
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\t":
            out.append("\\t")
        elif o < 32:
            out.append(" ")
        elif o < 127:
            out.append(ch)
        elif o <= 0xFFFF:
            out.append(f"\\U+{o:04X}")
        else:
            out.append("?")  # fuera del plano básico: AutoLISP no tiene cómo escribirlo
    out.append('"')
    return "".join(out)


def numero_lisp(x: Any) -> str:
    """Entero tal cual; real siempre con punto decimal (AutoLISP distingue 7 de 7.0)."""
    if isinstance(x, bool):
        return "1" if x else "0"
    if isinstance(x, int):
        return str(x)
    x = float(x)
    if not math.isfinite(x):
        x = 0.0
    s = f"{x:.10f}".rstrip("0")
    if s.endswith("."):
        s += "0"
    return "0.0" if s == "-0.0" else s


def _tipo_codigo(code: int) -> str:
    """Tipo de valor de un código de grupo DXF: «int», «real», «bool» o «str»."""
    if 10 <= code <= 59 or 110 <= code <= 149 or 210 <= code <= 239 or 460 <= code <= 469 or 1010 <= code <= 1059:
        return "real"
    if (60 <= code <= 79 or 90 <= code <= 99 or 170 <= code <= 179 or 270 <= code <= 289 or 370 <= code <= 389
            or 400 <= code <= 409 or 420 <= code <= 429 or 440 <= code <= 459 or 1060 <= code <= 1071):
        return "int"
    if 290 <= code <= 299:
        return "bool"
    return "str"


def valor_lisp(code: int, v: Any) -> str:
    """El valor de un par con el tipo que espera su código (un real nunca sale como entero)."""
    if isinstance(v, (tuple, list)):
        return " ".join(numero_lisp(float(c)) for c in v)
    tipo = _tipo_codigo(code)
    if tipo == "real":
        return numero_lisp(float(v))
    if tipo in ("int", "bool"):
        return numero_lisp(int(v))
    return texto_lisp(v)


def par_lisp(code: int, v: Any) -> str:
    """(8 . "NB-LOTE"), (40 . 0.35) o, para un punto, (10 1.0 2.0 0.0).

    Código -3 (datos extendidos): v = [(aplicación, [(código, valor), ...]), ...] →
    (-3 ("NEXTBRICK" (1000 . "...")))."""
    if code == -3:
        apps = " ".join("(" + texto_lisp(app) + "".join(" " + par_lisp(c, x) for c, x in datos) + ")"
                        for app, datos in v)
        return f"(-3 {apps})"
    if isinstance(v, (tuple, list)):
        return f"({code} {valor_lisp(code, v)})"
    return f"({code} . {valor_lisp(code, v)})"


def lista_lisp(pares: Iterable[Par]) -> str:
    """Lista citada lista para entmake: '((0 . "LINE") (8 . "0") ...)."""
    return "'(" + " ".join(par_lisp(c, v) for c, v in pares) + ")"


def atomo_lisp(v: Any) -> str:
    if v is None or v is False:
        return "nil"
    if v is True:
        return "T"
    if isinstance(v, (int, float)):
        return numero_lisp(v)
    return texto_lisp(v)


def alist_lisp(d: dict[str, Any]) -> str:
    """Diccionario plano → '(("clave" . valor) ("lista" v1 v2) ...). None → ("clave")."""
    partes = []
    for k, v in d.items():
        if isinstance(v, (list, tuple)):
            partes.append("(" + " ".join([texto_lisp(k), *(atomo_lisp(x) for x in v)]) + ")")
        elif v is None:
            partes.append(f"({texto_lisp(k)})")
        else:
            partes.append(f"({texto_lisp(k)} . {atomo_lisp(v)})")
    return "'(" + " ".join(partes) + ")"


# --------------------------------------------------------------------------- etiquetas DXF → pares


# códigos de punto: x en c, y en c+10 y, si viene, z en c+20
_PUNTOS = set(range(10, 19)) | {110, 111, 112, 210}
# identificadores y punteros del documento de ezdxf: en AutoCAD no existen
_FUERA = {5, 105, 330, 340, 341, 342, 343, 344, 345, 346, 347, 348, 360, 390}
# códigos de ángulo por tipo de entidad (grados en el DXF, radianes en AutoLISP)
ANGULOS: dict[str, set[int]] = {
    "TEXT": {50, 51}, "ATTRIB": {50, 51}, "MTEXT": {50}, "INSERT": {50}, "ARC": {50, 51},
    "DIMENSION": {50, 51, 52, 53}, "HATCH": {52, 53}, "STYLE": {50},
}
MAX_TROZO_MTEXT = 200  # AutoCAD admite 250 por código 3; se deja holgura


def etiquetas(entidad: Any, dxfversion: str = "AC1024") -> list[Par]:
    """Etiquetas DXF de una entidad o registro de tabla de ezdxf, como pares (código, valor)."""
    doc = getattr(entidad, "doc", None)
    tc = TagCollector(dxfversion=getattr(doc, "dxfversion", None) or dxfversion)
    entidad.export_dxf(tc)
    return [(t.code, t.value) for t in tc.tags]


def unir_puntos(pares: Sequence[Par]) -> list[Par]:
    """(10, x) (20, y) (30, z) → (10, (x, y, z)); sin z → (10, (x, y))."""
    out: list[Par] = []
    i, n = 0, len(pares)
    while i < n:
        code, val = pares[i]
        if isinstance(val, (tuple, list)):
            out.append((code, tuple(float(c) for c in val)))
            i += 1
            continue
        if code in _PUNTOS and i + 1 < n and pares[i + 1][0] == code + 10:
            pt = [float(val), float(pares[i + 1][1])]
            i += 2
            if i < n and pares[i][0] == code + 20:
                pt.append(float(pares[i][1]))
                i += 1
            out.append((code, tuple(pt)))
            continue
        out.append((code, val))
        i += 1
    return out


def limpiar(pares: Sequence[Par], *, fuera: set[int] = _FUERA) -> list[Par]:
    """Sin identificadores, grupos 102 {…} ni datos extendidos (≥ 1000)."""
    out: list[Par] = []
    en_grupo = False
    for code, val in pares:
        if code == 102:
            en_grupo = str(val).startswith("{")
            continue
        if en_grupo or code in fuera or code >= 1000:
            continue
        out.append((code, val))
    return out


def trozos(texto: str, n: int = MAX_TROZO_MTEXT) -> list[str]:
    """Corta un texto en trozos de a lo más n caracteres (al menos uno, aunque sea vacío)."""
    return [texto[i:i + n] for i in range(0, len(texto), n)] or [""]


def reagrupar_mtext(pares: Sequence[Par], n: int = MAX_TROZO_MTEXT) -> list[Par]:
    """Junta los códigos 3 y 1 de un MTEXT y los vuelve a cortar: 3, 3, …, 1."""
    texto = "".join(str(v) for c, v in pares if c in (1, 3))
    i0 = next((i for i, (c, _) in enumerate(pares) if c in (1, 3)), len(pares))
    resto = [p for p in pares if p[0] not in (1, 3)]
    t = trozos(texto, n)
    nuevos = [(3, x) for x in t[:-1]] + [(1, t[-1])]
    antes = sum(1 for p in pares[:i0] if p[0] not in (1, 3))
    return resto[:antes] + nuevos + resto[antes:]


def a_radianes(pares: Sequence[Par], tipo: str) -> list[Par]:
    cods = ANGULOS.get(tipo, set())
    return [(c, math.radians(float(v))) if c in cods and not isinstance(v, (tuple, list)) else (c, v) for c, v in pares]


def pares_entidad(entidad: Any, xdata_de: Sequence[str] = ()) -> list[Par]:
    """Lista para entmake de una entidad gráfica de ezdxf (LWPOLYLINE, HATCH, TEXT, MTEXT, DIMENSION…).

    Los datos extendidos se dejan fuera salvo los de las aplicaciones de `xdata_de` (p. ej. la marca
    con que el motor reconoce su propia huella), que van al final como (-3 ...)."""
    pares = limpiar(unir_puntos(etiquetas(entidad)))
    tipo = str(pares[0][1])
    if tipo == "DIMENSION":
        pares = [p for p in pares if p[0] != 2]  # el bloque lo regenera AutoCAD
    pares = a_radianes(pares, tipo)
    if tipo == "MTEXT":
        pares = reagrupar_mtext(pares)
    apps = [(app, [(int(c), v) for c, v in entidad.get_xdata(app)]) for app in xdata_de if entidad.has_xdata(app)]
    if apps:
        pares.append((-3, apps))
    return pares


def pares_tabla(registro: Any) -> list[Par] | None:
    """Registro de tabla simple (LTYPE, STYLE) para entmake; None si no se puede copiar tal cual."""
    pares = limpiar(unir_puntos(etiquetas(registro)))
    tipo = str(pares[0][1])
    if tipo == "LTYPE" and any(c == 74 and int(v) != 0 for c, v in pares):
        return None  # tipo de línea complejo (con textos o formas): necesita punteros
    return a_radianes(pares, tipo)


# variables de cota que se copian del estilo de ezdxf (nombre → código de grupo)
VARIABLES_COTA = (
    ("dimscale", 40), ("dimasz", 41), ("dimexo", 42), ("dimexe", 44), ("dimtxt", 140), ("dimgap", 147),
    ("dimlfac", 144), ("dimtad", 77), ("dimtih", 73), ("dimtoh", 74), ("dimjust", 280), ("dimdec", 271),
    ("dimzin", 78), ("dimlunit", 277), ("dimdsep", 278), ("dimclrd", 176), ("dimclre", 177), ("dimclrt", 178),
    # trazo oblicuo en vez de flecha, cuánto pasa la línea de cota, dónde va el texto si no cabe, fondo del texto
    ("dimtsz", 142), ("dimdle", 46), ("dimtix", 174), ("dimtofl", 172), ("dimatfit", 289), ("dimtmove", 279),
    ("dimtfill", 69),
)


def pares_estilo_cota(estilo: Any, *, escala: float = 1.0) -> list[Par]:
    """Estilo de cota (DIMSTYLE) con las variables del motor; el estilo de texto lo enlaza nextbrick.lsp."""
    pares: list[Par] = [(0, "DIMSTYLE"), (100, "AcDbSymbolTableRecord"), (100, "AcDbDimStyleTableRecord"),
                        (2, estilo.dxf.name), (70, 0)]
    for nombre, code in VARIABLES_COTA:
        if estilo.dxf.hasattr(nombre):
            v = estilo.dxf.get(nombre)
            if nombre == "dimscale":
                v = float(v or 1.0) * escala
            pares.append((code, v))
    if escala != 1.0 and not estilo.dxf.hasattr("dimscale"):
        pares.append((40, escala))
    return pares


def alternativa_cota(cota: Any) -> list[list[Par]]:
    """El dibujo de la cota que ya hizo ezdxf (líneas, flechas y texto) en la capa y color de la cota."""
    doc = getattr(cota, "doc", None)
    nombre = cota.dxf.get("geometry")
    bloque = doc.blocks.get(nombre) if (doc is not None and nombre) else None
    if bloque is None:
        return []
    capa = cota.dxf.layer
    color = cota.dxf.get("color", 256)
    out = []
    for e in bloque:
        if e.dxftype() in ("POINT", "ATTDEF"):
            continue  # puntos de definición (capa Defpoints): no se ven
        pares = [p for p in pares_entidad(e) if p[0] != 8]
        pares = [(62, color) if (c == 62 and int(v) == 0) else (c, v) for c, v in pares]  # PORBLOQUE → la cota
        if not any(c == 62 for c, _ in pares) and color != 256:
            pares.insert(1, (62, color))
        pares.insert(1, (8, capa))
        out.append(pares)
    return out


# --------------------------------------------------------------------------- programa


class Programa:
    """Respuesta para nextbrick.lsp: una forma por línea, solo funciones de `PERMITIDAS`."""

    def __init__(self, id_: str, comentario: str = "") -> None:
        self.id = id_
        cabecera = f"NextBrick - respuesta {id_} - {comentario}".rstrip(" -")
        # el archivo entero en ASCII, también el comentario (sin tildes ni símbolos)
        cabecera = unicodedata.normalize("NFKD", cabecera).encode("ascii", "ignore").decode()
        self.lineas: list[str] = [f";;; {cabecera}"]
        self.entidades = 0

    def _forma(self, nombre: str, *args: str) -> None:
        assert nombre in PERMITIDAS, nombre
        linea = "(" + " ".join([nombre, *args]) + ")"
        assert "\n" not in linea and "\r" not in linea
        self.lineas.append(linea)

    def inicio(self, zona: Sequence[float] | None = None) -> None:
        """Primera forma: `zona` (x0 y0 x1 y1) es lo que ocupará el dibujo, para encuadrarlo antes de tocarlo."""
        z = "nil" if zona is None else "'(" + " ".join(numero_lisp(float(v)) for v in zona) + ")"
        self._forma("nb:inicio", texto_lisp(self.id), z)

    def superponer(self, zona: Sequence[float]) -> None:
        """Primera forma de un dibujo que va encima de la lámina (NBDEMO): no borra la lámina, solo la capa NB-DEMO."""
        self._forma("nb:superponer", texto_lisp(self.id), "'(" + " ".join(numero_lisp(float(v)) for v in zona) + ")")

    def capa(self, nombre: str, color: int, grosor: int, descripcion: str = "") -> None:
        self._forma("nb:capa", texto_lisp(nombre), numero_lisp(int(color)), numero_lisp(int(grosor)), texto_lisp(descripcion))

    def tabla(self, pares: Sequence[Par]) -> None:
        self._forma("nb:tabla", lista_lisp(pares))

    def estilo_cota(self, pares: Sequence[Par], estilo_texto: str) -> None:
        self._forma("nb:estilo-cota", lista_lisp(pares), texto_lisp(estilo_texto))

    def entidad(self, pares: Sequence[Par], etiqueta: str | None = None,
                alternativa: Sequence[Sequence[Par]] | None = None) -> None:
        alt = "nil" if not alternativa else "(list " + " ".join(lista_lisp(a) for a in alternativa) + ")"
        self._forma("nb:e", lista_lisp(pares), atomo_lisp(etiqueta), alt)
        self.entidades += 1

    def detalle(self, linea: str) -> None:
        self._forma("nb:detalle", texto_lisp(linea))

    def fin(self, info: dict[str, Any]) -> None:
        self._forma("nb:fin", alist_lisp(info))

    def mensaje(self, texto: str) -> None:
        self._forma("nb:mensaje", texto_lisp(texto))

    def error(self, texto: str) -> None:
        self._forma("nb:error", texto_lisp(texto))

    def texto(self) -> str:
        return "\n".join(self.lineas) + "\n"


def respuesta_error(id_: str, mensaje: str) -> str:
    p = Programa(id_, "error")
    p.error(mensaje)
    return p.texto()


def respuesta_mensaje(id_: str, mensaje: str, info: dict[str, Any] | None = None) -> str:
    p = Programa(id_, "mensaje")
    p.mensaje(mensaje)
    if info is not None:
        p.fin(info)
    return p.texto()


def tablas_de(doc: Drawing, prog: Programa, capas: dict[str, tuple[int, int, str]], *, escala_cotas: float = 1.0,
              apagadas: Iterable[str] = ()) -> None:
    """Capas, tipos de línea usados, estilos de texto usados y estilos de cota usados, en ese orden.

    Las capas de `apagadas` se crean apagadas (color negativo, como en el DXF)."""
    apagadas = set(apagadas)
    for nombre, (color, grosor, desc) in capas.items():
        prog.capa(nombre, -abs(color) if nombre in apagadas else color, grosor, desc)
    msp = doc.modelspace()
    tipos = sorted({e.dxf.get("linetype") for e in msp if e.dxf.hasattr("linetype")} - {None, "BYLAYER", "BYBLOCK", "CONTINUOUS", "Continuous", "ByLayer", "ByBlock"})
    for t in tipos:
        lt = doc.linetypes.get(t)
        pares = pares_tabla(lt) if lt is not None else None
        if pares:
            prog.tabla(pares)
    estilos = sorted({e.dxf.get("style") for e in msp if e.dxftype() in ("TEXT", "MTEXT") and e.dxf.hasattr("style")} - {None})
    cotas = sorted({e.dxf.get("dimstyle") for e in msp if e.dxftype() == "DIMENSION"} - {None})
    estilos_cota = [doc.dimstyles.get(c) for c in cotas if doc.dimstyles.get(c) is not None]
    for ds in estilos_cota:
        t = ds.dxf.get("dimtxsty")
        if t and t not in estilos:
            estilos.append(t)
    for s in estilos:
        st = doc.styles.get(s)
        pares = pares_tabla(st) if st is not None else None
        if pares:
            prog.tabla(pares)
    for ds in estilos_cota:
        prog.estilo_cota(pares_estilo_cota(ds, escala=escala_cotas), ds.dxf.get("dimtxsty") or "Standard")
