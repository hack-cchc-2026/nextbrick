"""El catálogo vigente: el base (`datos/catalogo.json`) con los cambios que hizo la empresa.

`recursos_con_catalogo` devuelve los mismos `Recursos` si no hay cambios (la demo queda
idéntica) o una copia nueva con las partidas agregadas y los nombres visibles ajustados. El
nombre de cada partida agregada entra también al diccionario (como los del catálogo base en
`sinonimos.json`), con menos prioridad que la semilla y que lo aprendido.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence

from nextbrick_estudio.catalogo_almacen import PartidaAdministrada
from nextbrick_estudio.normaliza import PartidaCatalogo
from nextbrick_estudio.numeros import normalizar_texto
from nextbrick_estudio.pipeline import Recursos


def huella(cambios: Sequence[PartidaAdministrada]) -> str:
    """Cambia si cambia cualquier partida: con ella el servicio sabe cuándo recalcular."""
    base = "\n".join(p.model_dump_json() for p in cambios)
    return hashlib.sha256(base.encode("utf-8")).hexdigest()[:16]


def _aplicar(catalogo: dict[str, PartidaCatalogo],
             cambio: PartidaAdministrada) -> PartidaCatalogo | None:
    previa = catalogo.get(cambio.codigo)
    if cambio.origen == "base":  # solo el nombre visible; si el código ya no existe, se ignora
        return previa.model_copy(update={"nombre": cambio.nombre}) if previa else None
    if previa is not None:  # nunca pisar una partida base con una agregada del mismo código
        return previa
    return PartidaCatalogo(codigo=cambio.codigo, nombre=cambio.nombre, unidad=cambio.unidad,
                           especialidad=cambio.especialidad)


def recursos_con_catalogo(recursos: Recursos,
                          cambios: Sequence[PartidaAdministrada]) -> Recursos:
    if not cambios:
        return recursos
    catalogo = dict(recursos.catalogo)
    for cambio in cambios:
        partida = _aplicar(catalogo, cambio)
        if partida is not None:
            catalogo = {**catalogo, cambio.codigo: partida}
    nombres = {normalizar_texto(c.nombre): c.codigo for c in cambios
               if c.origen == "agregada" and c.codigo not in recursos.catalogo}
    return recursos.model_copy(update={
        "catalogo": catalogo, "diccionario": {**nombres, **recursos.diccionario}})
