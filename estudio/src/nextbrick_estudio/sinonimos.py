"""Administrar lo aprendido: listar, agregar a mano y borrar sinónimos (paso 09).

Un sinónimo lleva el texto del oferente (normalizado) a un código NextBrick. Los de
catálogo vienen de `datos/sinonimos.json` y no se tocan; los aprendidos viven en el
repositorio (`estudio_sinonimos`) y se usan al leer las cotizaciones que se suben desde la
web (`recursos_con_aprendidos`). Cada cambio queda en la auditoría.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from typing import Any

from nextbrick_estudio import auditoria
from nextbrick_estudio.numeros import normalizar_texto
from nextbrick_estudio.pipeline import Recursos
from nextbrick_estudio.servicio import NoEncontrado, Servicio

MAX_TEXTO = 200

Json = dict[str, Any]


class SinonimoInvalido(ValueError):
    pass


def id_sinonimo(texto_normalizado: str) -> str:
    """Id estable y corto para la URL (el texto puede traer espacios, `/` o `ø`)."""
    return hashlib.sha256(texto_normalizado.encode("utf-8")).hexdigest()[:12]


def recursos_con_aprendidos(servicio: Servicio) -> Recursos:
    """Los recursos con el diccionario semilla más lo aprendido (lo aprendido manda)."""
    aprendidos = dict(servicio.repo.sinonimos_aprendidos())
    if not aprendidos:
        return servicio.recursos
    return servicio.recursos.model_copy(
        update={"diccionario": {**servicio.recursos.diccionario, **aprendidos}})


def _textos_por_licitacion(servicio: Servicio) -> dict[str, list[str]]:
    """Por licitación cargada: la descripción cruda de cada línea de cotización."""
    return {i: _descripciones(servicio, i) for i in (lic["id"] for lic in servicio.licitaciones())}


def _descripciones(servicio: Servicio, licitacion_id: str) -> list[str]:
    return [linea.cruda.descripcion for cot in servicio.resultado(licitacion_id).cotizaciones
            for linea in cot.lineas]


def _usos(textos: dict[str, list[str]]) -> Counter[str]:
    """Cuántas líneas de las licitaciones cargadas (con subidas) traen cada texto."""
    return Counter(normalizar_texto(t) for lista in textos.values() for t in lista)


def _original_de_lineas(textos: dict[str, list[str]]) -> dict[str, str]:
    """Primera forma escrita por el oferente de cada texto normalizado."""
    vistos: dict[str, str] = {}
    for lista in textos.values():
        for t in lista:
            vistos.setdefault(normalizar_texto(t), t.strip())
    return vistos


def _nombre(servicio: Servicio, codigo: str) -> str | None:
    partida = servicio.recursos.catalogo.get(codigo)
    return partida.nombre if partida else None


def listar(servicio: Servicio) -> Json:
    textos = _textos_por_licitacion(servicio)
    usos, originales = _usos(textos), _original_de_lineas(textos)
    aprendidos = [
        {"id": id_sinonimo(d["texto_normalizado"]), "texto_normalizado": d["texto_normalizado"],
         "texto_original": d.get("texto_original") or originales.get(d["texto_normalizado"]),
         "licitacion_origen": d.get("licitacion_origen"),
         "codigo": d["codigo"], "partida_nombre": _nombre(servicio, d["codigo"]),
         "autor": d["autor"], "creado_en": d["creado_en"],
         "usos": usos.get(d["texto_normalizado"], 0), "origen": "aprendido"}
        for d in servicio.repo.sinonimos_detalle()
    ]
    catalogo = [
        {"texto_normalizado": t, "codigo": c, "partida_nombre": _nombre(servicio, c),
         "usos": usos.get(t, 0), "origen": "catalogo"}
        for t, c in sorted(servicio.recursos.diccionario.items())
    ]
    return {"aprendidos": aprendidos, "catalogo": catalogo}


def _buscar(servicio: Servicio, sinonimo_id: str) -> Json | None:
    return next((dict(d) for d in servicio.repo.sinonimos_detalle()
                 if id_sinonimo(d["texto_normalizado"]) == sinonimo_id), None)


def agregar(servicio: Servicio, texto: str, codigo: str, autor: str) -> Json:
    """Guarda (o reemplaza) el sinónimo. `reemplazo` es `{antes: código}` si ese texto ya
    llevaba a otro código, o None si era nuevo (o ya llevaba al mismo)."""
    texto, codigo = (texto or "").strip(), (codigo or "").strip().upper()
    clave = normalizar_texto(texto)
    if not clave:
        raise SinonimoInvalido("El texto del sinónimo no puede estar vacío.")
    if len(texto) > MAX_TEXTO:
        raise SinonimoInvalido(f"El texto del sinónimo no puede pasar de {MAX_TEXTO} caracteres.")
    if codigo not in servicio.recursos.catalogo:
        raise SinonimoInvalido(f"El código {codigo or '(vacío)'} no existe en el catálogo NextBrick.")
    previo = servicio.repo.sinonimos_aprendidos().get(clave)
    servicio.repo.guardar_sinonimo(texto, codigo, autor)
    auditoria.registrar(servicio.repo, licitacion_id=None, accion="agregar_sinonimo",
                        objetivo=clave, antes={"codigo": previo}, despues={"codigo": codigo},
                        autor=autor)
    guardado = next(s for s in listar(servicio)["aprendidos"] if s["texto_normalizado"] == clave)
    reemplazo = {"antes": previo} if previo is not None and previo != codigo else None
    return {**guardado, "reemplazo": reemplazo}


def borrar(servicio: Servicio, sinonimo_id: str, autor: str) -> Json:
    previo = _buscar(servicio, sinonimo_id)
    if previo is None:
        raise NoEncontrado(f"No existe el sinónimo aprendido {sinonimo_id}")
    servicio.repo.olvidar_sinonimos([previo["texto_normalizado"]])
    auditoria.registrar(servicio.repo, licitacion_id=None, accion="borrar_sinonimo",
                        objetivo=previo["texto_normalizado"],
                        antes={"codigo": previo["codigo"]}, despues={"codigo": None},
                        autor=autor)
    return {"ok": True, "id": sinonimo_id, "texto_normalizado": previo["texto_normalizado"],
            "codigo": previo["codigo"]}


ACCIONES_SINONIMO = ("agregar_sinonimo", "borrar_sinonimo")


def eventos_de_licitacion(servicio: Servicio, licitacion_id: str) -> list[Json]:
    """Auditoría de una licitación: sus eventos más los de sinónimos (que se guardan una sola
    vez, sin licitación) cuyo texto aparece en alguna de sus líneas, en orden cronológico."""
    propios = auditoria.eventos(servicio.repo, licitacion_id)
    textos = {normalizar_texto(t) for t in _descripciones(servicio, licitacion_id)}
    de_sinonimos = [e for e in auditoria.eventos(servicio.repo)
                    if e["licitacion_id"] is None and e["accion"] in ACCIONES_SINONIMO
                    and e["objetivo"] in textos]
    return sorted([*propios, *de_sinonimos], key=lambda e: e["fecha"])
