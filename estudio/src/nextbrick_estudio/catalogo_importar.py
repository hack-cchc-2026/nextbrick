"""Importación masiva del catálogo desde una planilla (csv o xlsx).

Columnas (el encabezado se busca en las primeras 30 filas, en cualquier orden):
  código (opcional) · nombre · unidad · especialidad · sinónimos (separados por `;` o `|`)

Por fila:
  - código que ya existe (o, sin código, un nombre igual al de una partida vigente):
    se **actualiza** (las base solo cambian el nombre visible) y se suman sus sinónimos;
  - código nuevo o sin código: se **agrega** (sin código, se genera con la regla de `catalogo`);
  - cualquier problema deja la fila **dudosa** con su motivo; las demás filas igual se cargan.
Todo lo válido se guarda junto al final y cada cambio queda en la auditoría.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from typing import Any

from nextbrick_estudio import catalogo as cat
from nextbrick_estudio import historico_lectura as hl
from nextbrick_estudio.catalogo_almacen import PartidaAdministrada
from nextbrick_estudio.config import Config
from nextbrick_estudio.lectura import Grilla
from nextbrick_estudio.normaliza import PartidaCatalogo
from nextbrick_estudio.numeros import normalizar_texto
from nextbrick_estudio.repositorio import ahora_iso
from nextbrick_estudio.servicio import Servicio

MAX_FILAS = 500
MAX_DUDOSAS_EN_RESPUESTA = 100
_SEPARADOR_SINONIMOS = re.compile(r"[;|]")
MENSAJE_SIN_TABLA = ("No se encontró la tabla del catálogo: se necesita una fila de encabezado "
                     "con al menos «nombre» y «unidad» (y «especialidad», «código», «sinónimos»).")

Json = dict[str, Any]


def campo(encabezado: str) -> str | None:
    h = normalizar_texto(encabezado)
    if h.startswith("sinonimo"):
        return "sinonimos"
    if h.startswith("cod"):
        return "codigo"
    if h.startswith(("especialidad", "disciplina")) or h == "esp":
        return "especialidad"
    if h.startswith("unid") or h in ("ud", "un", "u"):
        return "unidad"
    if h.startswith(("nombre", "descripcion", "partida")):
        return "nombre"
    return None


@dataclass(frozen=True)
class Estado:
    """Lo leído hasta la fila actual (se reemplaza, no se muta)."""

    catalogo: dict[str, PartidaCatalogo]
    base: frozenset[str]
    cambios: dict[str, PartidaAdministrada]
    por_nombre: dict[str, str]
    guardar: dict[str, PartidaAdministrada] = field(default_factory=dict)
    agregadas: tuple[str, ...] = ()
    actualizadas: tuple[str, ...] = ()
    sinonimos: tuple[tuple[str, str], ...] = ()
    dudosas: tuple[Json, ...] = ()


def _sinonimos(valor: object) -> list[str]:
    return [t.strip() for t in _SEPARADOR_SINONIMOS.split(hl.texto(valor) or "") if t.strip()]


def _con_partida(e: Estado, p: PartidaAdministrada, nueva: bool) -> Estado:
    vista = (PartidaCatalogo(codigo=p.codigo, nombre=p.nombre, unidad=p.unidad,
                             especialidad=p.especialidad) if p.origen == "agregada"
             else e.catalogo[p.codigo].model_copy(update={"nombre": p.nombre}))
    lista = "agregadas" if nueva else "actualizadas"
    ya = p.codigo in getattr(e, lista) or (not nueva and p.codigo in e.agregadas)
    return replace(
        e, catalogo={**e.catalogo, p.codigo: vista}, cambios={**e.cambios, p.codigo: p},
        por_nombre={**e.por_nombre, normalizar_texto(p.nombre): p.codigo},
        guardar={**e.guardar, p.codigo: p},
        **({} if ya else {lista: (*getattr(e, lista), p.codigo)}))


def _actualizada(e: Estado, codigo: str, nombre: str, unidad: str | None, cfg: Config,
                 autor: str) -> PartidaAdministrada:
    vigente = e.catalogo[codigo]
    nombre_ok = cat.validar_nombre(nombre)
    unidad_ok = cat.validar_unidad(unidad, cfg) if unidad else vigente.unidad
    if codigo in e.base:
        if unidad_ok != vigente.unidad:
            raise cat.PartidaBase(f"{codigo} es del catálogo base: su unidad no se puede "
                                  "cambiar (solo el nombre visible).")
        return PartidaAdministrada(codigo=codigo, nombre=nombre_ok, unidad=vigente.unidad,
                                   especialidad=vigente.especialidad, origen="base",
                                   autor=autor, actualizado_en=ahora_iso())
    if unidad_ok != vigente.unidad:
        raise cat.PartidaInvalida(f"{codigo} ya existe con unidad {vigente.unidad}: cambia la "
                                  "unidad desde el catálogo (PATCH), no en la importación.")
    return e.cambios[codigo].model_copy(update={"nombre": nombre_ok, "autor": autor,
                                                "actualizado_en": ahora_iso()})


def _fila(e: Estado, fila: tuple[object, ...], cols: hl.Columnas, cfg: Config,
          autor: str) -> Estado:
    valor = {c: hl.texto(hl.celda(fila, cols, c)) for c in ("codigo", "nombre", "unidad",
                                                              "especialidad")}
    sinonimos = cat.validar_sinonimos(_sinonimos(hl.celda(fila, cols, "sinonimos")))
    if not valor["nombre"]:
        raise cat.PartidaInvalida("Falta el nombre de la partida.")
    codigo = (valor["codigo"] or "").strip().upper() or e.por_nombre.get(
        normalizar_texto(valor["nombre"]), "")
    if codigo in e.catalogo:
        partida = _actualizada(e, codigo, valor["nombre"], valor["unidad"], cfg, autor)
        nueva = False
    else:
        partida, _ = cat.nueva_partida({**valor, "codigo": codigo}, e.catalogo, cfg, autor)
        nueva = True
    con = _con_partida(e, partida, nueva)
    return replace(con, sinonimos=(*con.sinonimos, *((t, partida.codigo) for t in sinonimos)))


def _tabla(hojas: list[tuple[str | None, Grilla]]) -> tuple[Grilla, int, hl.Columnas]:
    for _, grilla in hojas:
        encontrado = hl.buscar_encabezado(grilla, campo,
                                          (frozenset({"nombre"}), frozenset({"unidad"})))
        if encontrado:
            return grilla, encontrado[0], encontrado[1]
    raise hl.HistoricoIlegible(MENSAJE_SIN_TABLA)


def leer(servicio: Servicio, hojas: list[tuple[str | None, Grilla]], autor: str) -> Estado:
    """Recorre la planilla sin guardar nada. Lanza `hl.HistoricoIlegible`/`HistoricoInvalido`."""
    grilla, n_encabezado, cols = _tabla(hojas)
    filas = [(n + 1, f) for n, f in enumerate(grilla)
             if n > n_encabezado and not hl.fila_vacia(f)]
    if len(filas) > MAX_FILAS:
        raise hl.HistoricoInvalido(
            f"El archivo trae {len(filas)} filas; el máximo por importación es {MAX_FILAS}.")
    recursos = servicio.recursos
    estado = Estado(catalogo=dict(recursos.catalogo),
                    base=frozenset(servicio.recursos_base_catalogo),
                    cambios={p.codigo: p for p in servicio.catalogo.partidas()},
                    por_nombre={normalizar_texto(p.nombre): c
                                for c, p in recursos.catalogo.items()})
    for n, fila in filas:
        try:
            estado = _fila(estado, fila, cols, recursos.config, autor)
        except (cat.PartidaInvalida, cat.PartidaDuplicada, cat.PartidaBase) as e:
            estado = replace(estado, dudosas=(*estado.dudosas, {"fila": n, "motivo": str(e)}))
    return estado


def importar(servicio: Servicio, hojas: list[tuple[str | None, Grilla]], archivo: str,
             autor: str) -> Json:
    previas = {p.codigo: p for p in servicio.catalogo.partidas()}
    vigente = servicio.recursos.catalogo
    estado = leer(servicio, hojas, autor)
    servicio.catalogo.guardar(estado.guardar.values())
    for codigo, p in estado.guardar.items():
        nueva = codigo in estado.agregadas
        antes = None if nueva else cat._vista(previas.get(codigo) or vigente.get(codigo))
        cat._evento(servicio, "agregar_partida" if nueva else "actualizar_partida", codigo,
                    antes, {**(cat._vista(p) or {}), "importacion": archivo}, autor)
    conocidos = {**servicio.recursos.diccionario, **servicio.repo.sinonimos_aprendidos()}
    nuevos = [(t, c) for t, c in dict.fromkeys(estado.sinonimos)
              if conocidos.get(normalizar_texto(t)) != c]
    for texto, codigo in nuevos:
        cat.guardar_sinonimo(servicio, texto, codigo, autor)
    return {"archivo": archivo, "agregadas": len(estado.agregadas),
            "actualizadas": len(estado.actualizadas), "sinonimos_agregados": len(nuevos),
            "codigos_agregados": list(estado.agregadas),
            "codigos_actualizados": list(estado.actualizadas),
            "dudosas": list(estado.dudosas[:MAX_DUDOSAS_EN_RESPUESTA]),
            "n_dudosas": len(estado.dudosas)}
