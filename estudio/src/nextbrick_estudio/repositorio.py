"""Estado que deja la persona: decisiones sobre hallazgos, adjudicación y sinónimos aprendidos.

Detrás de `Repositorio` para poder cambiar la memoria por Postgres (Neon, `DATABASE_URL`)
sin tocar el resto. Hoy solo existe `RepositorioMemoria` (se pierde al reiniciar).
"""

from __future__ import annotations

import threading
from collections.abc import Iterable, Mapping
from typing import Literal, Protocol

from nextbrick_estudio.modelos import Inmutable
from nextbrick_estudio.numeros import normalizar_texto

EstadoHallazgo = Literal["pendiente", "confirmada", "descartada"]


class Adjudicacion(Inmutable):
    licitacion: str
    oferente: str
    registrada_en: str


class Repositorio(Protocol):
    def decisiones(self, licitacion_id: str) -> Mapping[str, EstadoHallazgo]: ...

    def guardar_decision(self, licitacion_id: str, hallazgo_id: str,
                         estado: EstadoHallazgo) -> None: ...

    def adjudicacion(self, licitacion_id: str) -> Adjudicacion | None: ...

    def guardar_adjudicacion(self, adjudicacion: Adjudicacion) -> None: ...

    def sinonimos_aprendidos(self) -> Mapping[str, str]: ...

    def guardar_sinonimo(self, texto: str, codigo: str) -> None: ...

    def olvidar_sinonimos(self, textos: Iterable[str]) -> None:
        """Borra los sinónimos aprendidos de esos textos (los deja como en la semilla)."""
        ...

    def reiniciar(self, licitacion_id: str) -> None:
        """Borra decisiones y adjudicación de la licitación (los sinónimos se olvidan aparte)."""
        ...


class RepositorioMemoria:
    """Implementación en memoria. Cada escritura reemplaza el diccionario (no lo muta)."""

    def __init__(self) -> None:
        self._candado = threading.Lock()
        self._decisiones: dict[str, dict[str, EstadoHallazgo]] = {}
        self._adjudicaciones: dict[str, Adjudicacion] = {}
        self._sinonimos: dict[str, str] = {}

    def decisiones(self, licitacion_id: str) -> Mapping[str, EstadoHallazgo]:
        return dict(self._decisiones.get(licitacion_id, {}))

    def guardar_decision(self, licitacion_id: str, hallazgo_id: str,
                         estado: EstadoHallazgo) -> None:
        with self._candado:
            previas = self._decisiones.get(licitacion_id, {})
            self._decisiones = {**self._decisiones,
                                licitacion_id: {**previas, hallazgo_id: estado}}

    def adjudicacion(self, licitacion_id: str) -> Adjudicacion | None:
        return self._adjudicaciones.get(licitacion_id)

    def guardar_adjudicacion(self, adjudicacion: Adjudicacion) -> None:
        with self._candado:
            self._adjudicaciones = {**self._adjudicaciones, adjudicacion.licitacion: adjudicacion}

    def sinonimos_aprendidos(self) -> Mapping[str, str]:
        return dict(self._sinonimos)

    def reiniciar(self, licitacion_id: str) -> None:
        with self._candado:
            self._decisiones = {k: v for k, v in self._decisiones.items() if k != licitacion_id}
            self._adjudicaciones = {k: v for k, v in self._adjudicaciones.items()
                                    if k != licitacion_id}

    def guardar_sinonimo(self, texto: str, codigo: str) -> None:
        with self._candado:
            self._sinonimos = {**self._sinonimos, normalizar_texto(texto): codigo}

    def olvidar_sinonimos(self, textos: Iterable[str]) -> None:
        claves = {normalizar_texto(t) for t in textos}
        with self._candado:
            self._sinonimos = {k: v for k, v in self._sinonimos.items() if k not in claves}
