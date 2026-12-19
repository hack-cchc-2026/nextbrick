"""Un lector mínimo de AutoLISP para las pruebas: textos, números, símbolos, listas, pares y '.

Sirve para dos cosas sin abrir AutoCAD: comprobar que nextbrick.lsp tiene los paréntesis en orden
(forma por forma, con su línea) y leer las respuestas del puente como datos para revisar cada
lista de entmake (códigos, capas, cantidad de vértices…).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_NUM = re.compile(r"^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$")


@dataclass(frozen=True)
class Simbolo:
    nombre: str

    def __repr__(self) -> str:
        return self.nombre


@dataclass(frozen=True)
class Par:
    """Par con punto: (a . b)."""
    a: object
    b: object


class ErrorLectura(ValueError):
    pass


def _texto(s: str, i: int) -> tuple[str, int]:
    out = []
    i += 1
    while i < len(s):
        c = s[i]
        if c == '"':
            return "".join(out), i + 1
        if c == "\\":
            n = s[i + 1]
            if n == "U" and s[i + 2] == "+":
                out.append(chr(int(s[i + 3:i + 7], 16)))
                i += 7
                continue
            out.append({"n": "\n", "t": "\t", "r": "\r", "e": "\x1b"}.get(n, n))
            i += 2
            continue
        out.append(c)
        i += 1
    raise ErrorLectura("texto sin cerrar")


def _saltar(s: str, i: int) -> int:
    while i < len(s):
        if s[i] in " \t\r\n":
            i += 1
        elif s[i] == ";":
            if s.startswith(";|", i):  # comentario de bloque ;| ... |;
                j = s.find("|;", i + 2)
                i = len(s) if j < 0 else j + 2
            else:
                j = s.find("\n", i)
                i = len(s) if j < 0 else j + 1
        else:
            break
    return i


def leer(s: str, i: int = 0) -> tuple[object, int]:
    """Una forma desde la posición i: (valor, posición siguiente)."""
    i = _saltar(s, i)
    if i >= len(s):
        raise ErrorLectura("fin inesperado")
    c = s[i]
    if c == "(":
        items: list[object] = []
        i += 1
        while True:
            i = _saltar(s, i)
            if i >= len(s):
                raise ErrorLectura("lista sin cerrar")
            if s[i] == ")":
                i += 1
                if len(items) == 3 and items[1] == Simbolo("."):
                    return Par(items[0], items[2]), i
                return items, i
            v, i = leer(s, i)
            items.append(v)
    if c == ")":
        raise ErrorLectura("paréntesis de cierre de más")
    if c == "'":
        v, i = leer(s, i + 1)
        return [Simbolo("QUOTE"), v], i
    if c == '"':
        return _texto(s, i)
    j = i
    while j < len(s) and s[j] not in " \t\r\n()\";'":
        j += 1
    tok = s[i:j]
    if _NUM.match(tok):
        return (float(tok) if any(x in tok for x in ".eE") else int(tok)), j
    if tok.upper() == "NIL":
        return None, j
    return Simbolo(tok.upper()), j


def leer_todo(s: str) -> list[object]:
    out, i = [], 0
    while True:
        i = _saltar(s, i)
        if i >= len(s):
            return out
        v, i = leer(s, i)
        out.append(v)


def datos(x: object) -> object:
    """Quita las comillas: [QUOTE, v] → v, y (list a b) → [a, b], recursivamente."""
    if isinstance(x, list) and len(x) == 2 and x[0] == Simbolo("QUOTE"):
        return x[1]
    if isinstance(x, list) and x and x[0] == Simbolo("LIST"):
        return [datos(v) for v in x[1:]]
    return x


def a_pares(lista: list) -> list[tuple[int, object]]:
    """Lista de entmake leída → [(código, valor)]; un punto (10 x y z) queda como (10, (x, y, z))."""
    out = []
    for item in lista:
        if isinstance(item, Par):
            out.append((item.a, item.b))
        elif isinstance(item, list) and item and isinstance(item[0], int):
            out.append((item[0], tuple(item[1:])))
        else:
            raise ErrorLectura(f"elemento inesperado en una lista de entmake: {item!r}")
    return out
