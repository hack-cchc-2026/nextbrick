"""Estado que deja la persona (decisiones, adjudicación, sinónimos) y el gasto del modelo.

El gasto del modelo: borradores de consulta ya redactados, respuestas del modelo ya pagadas
(para no repetirlas en cada arranque) y el contador de llamadas del día (tope en `gasto`).

Detrás de `Repositorio` para poder cambiar la memoria por Postgres (Neon, `DATABASE_URL`)
sin tocar el resto. Hoy solo existe `RepositorioMemoria` (se pierde al reiniciar).
"""

from __future__ import annotations

import threading
from collections.abc import Iterable, Mapping
from datetime import datetime, timezone
from types import MappingProxyType
from typing import Any, Literal, Protocol

from nextbrick_estudio.modelos import Inmutable
from nextbrick_estudio.numeros import normalizar_texto

EstadoHallazgo = Literal["pendiente", "confirmada", "descartada"]


class Adjudicacion(Inmutable):
    licitacion: str
    oferente: str
    registrada_en: str
    criterio: str | None = None  # preset con que se adjudicó (None: adjudicación vieja)


class Repositorio(Protocol):
    def decisiones(self, licitacion_id: str) -> Mapping[str, EstadoHallazgo]: ...

    def guardar_decision(self, licitacion_id: str, hallazgo_id: str,
                         estado: EstadoHallazgo) -> None: ...

    def adjudicacion(self, licitacion_id: str) -> Adjudicacion | None: ...

    def guardar_adjudicacion(self, adjudicacion: Adjudicacion) -> None: ...

    def sinonimos_aprendidos(self) -> Mapping[str, str]: ...

    def guardar_sinonimo(self, texto: str, codigo: str, autor: str | None = None,
                         licitacion_origen: str | None = None) -> None:
        """Aprende el sinónimo guardando cómo lo escribió el oferente (`texto`) y, si se
        aprendió al confirmar una partida, la licitación de origen."""
        ...

    def sinonimos_detalle(self) -> tuple[Mapping[str, Any], ...]:
        """Los sinónimos aprendidos con quién y cuándo: `texto_normalizado`, `codigo`,
        `autor` (None si se aprendió antes de la auditoría), `creado_en` (ISO), `texto_original`
        y `licitacion_origen` (None si se aprendió antes de guardarlos)."""
        ...

    def olvidar_sinonimos(self, textos: Iterable[str]) -> None:
        """Borra los sinónimos aprendidos de esos textos (los deja como en la semilla)."""
        ...

    def reiniciar(self, licitacion_id: str) -> None:
        """Borra decisiones, adjudicación, cotizaciones subidas desde la web (y sus versiones),
        rondas de mejor oferta, el ciclo de las consultas al oferente (enviadas y respuestas)
        y las corridas del agente (la bitácora no cuenta revisiones de lo que ya no está).
        Los sinónimos se olvidan aparte.
        No borra las consultas guardadas ni el gasto del modelo: repetir la demo no paga."""
        ...

    def consulta_guardada(self, licitacion_id: str, hallazgo_id: str) -> Mapping[str, Any] | None:
        """El borrador de consulta ya redactado para ese hallazgo, o None."""
        ...

    def guardar_consulta(self, licitacion_id: str, hallazgo_id: str,
                         consulta: Mapping[str, Any]) -> None: ...

    def respuesta_llm(self, clave: str) -> Mapping[str, Any] | None:
        """Respuesta del modelo ya pagada para esa clave (hash de la pregunta), o None."""
        ...

    def guardar_respuesta_llm(self, clave: str, respuesta: Mapping[str, Any]) -> None: ...

    def reservar_llamada_llm(self, dia: str, tope: int) -> bool:
        """Suma una llamada al día si quedan bajo el tope (atómico). False si ya se llegó."""
        ...

    def llamadas_llm(self, dia: str) -> int: ...

    def sumar_tokens_llm(self, dia: str, modelo: str, entrada: int, salida: int,
                         cacheados: int) -> None:
        """Suma los tokens de una llamada al día y modelo (atómico entre instancias)."""
        ...

    def tokens_llm(self, dia: str | None = None) -> Mapping[str, Mapping[str, int]]:
        """Tokens por modelo (`entrada`, `salida`, `cacheados`, `llamadas`) de ese día, o de
        todos los días si `dia` es None."""
        ...

    def guardar_corrida(self, licitacion_id: str, corrida_id: str,
                        corrida: Mapping[str, Any]) -> None:
        """Bitácora de una corrida del agente. `reiniciar` la borra con las de su licitación."""
        ...

    def ultima_corrida(self, licitacion_id: str) -> Mapping[str, Any] | None: ...

    def corridas(self, licitacion_id: str) -> tuple[Mapping[str, Any], ...]:
        """Todas las corridas de esa licitación, de la más antigua a la más nueva."""
        ...

    def cotizaciones_subidas(self, licitacion_id: str) -> tuple[Mapping[str, Any], ...]:
        """Cotizaciones subidas desde la web (ya leídas y normalizadas), en orden de llegada."""
        ...

    def guardar_cotizacion_subida(self, licitacion_id: str, clave_oferente: str,
                                  cotizacion: Mapping[str, Any]) -> bool:
        """Guarda la cotización; reemplaza la del mismo oferente. True si reemplazó una."""
        ...

    def borrar_cotizacion_subida(self, licitacion_id: str, clave_oferente: str) -> None:
        """Quita la subida de ese oferente (vuelve a regir la de la carpeta, si la hay)."""
        ...

    def versiones_cotizacion(self, licitacion_id: str,
                             clave_oferente: str) -> tuple[Mapping[str, Any], ...]:
        """Versiones guardadas de la cotización de un oferente (ver `versiones`), por número."""
        ...

    def guardar_version_cotizacion(self, licitacion_id: str, clave_oferente: str, numero: int,
                                   version: Mapping[str, Any]) -> None: ...

    def version_vigente(self, licitacion_id: str, clave_oferente: str) -> int | None:
        """Número de la versión vigente elegida, o None (rige la última)."""
        ...

    def marcar_version_vigente(self, licitacion_id: str, clave_oferente: str,
                               numero: int) -> None: ...

    def rondas(self, licitacion_id: str) -> tuple[Mapping[str, Any], ...]:
        """Rondas de mejor oferta de la licitación (ver `rondas`), por número."""
        ...

    def guardar_ronda(self, licitacion_id: str, numero: int, datos: Mapping[str, Any]) -> None:
        """Crea o reemplaza la ronda con ese número."""
        ...

    def licitaciones_creadas(self) -> tuple[Mapping[str, Any], ...]:
        """Licitaciones creadas desde la web (`licitaciones_creadas`), en orden de creación."""
        ...

    def licitacion_creada(self, licitacion_id: str) -> Mapping[str, Any] | None: ...

    def guardar_licitacion_creada(self, licitacion_id: str, datos: Mapping[str, Any]) -> None: ...

    def borrar_licitacion_creada(self, licitacion_id: str) -> bool:
        """Borra la licitación y todo su estado (decisiones, adjudicación, subidas, consultas
        y corridas). False si no existía."""
        ...

    def registrar_evento(self, evento: Mapping[str, Any]) -> None:
        """Suma un evento a la auditoría (ver `auditoria`). `reiniciar` nunca la borra."""
        ...

    def eventos(self, licitacion_id: str | None = None) -> tuple[Mapping[str, Any], ...]:
        """Eventos en orden cronológico: los de esa licitación o, con None, todos."""
        ...

    def consultas_oferente(self, licitacion_id: str) -> tuple[Mapping[str, Any], ...]:
        """Ciclo de cada consulta al oferente (borrador, envío, respuestas), en orden de creación."""
        ...

    def guardar_consulta_oferente(self, licitacion_id: str, hallazgo_id: str,
                                  datos: Mapping[str, Any]) -> None:
        """Crea o reemplaza el ciclo de la consulta de ese hallazgo (conserva su lugar)."""
        ...

    def presupuesto_cargado(self, licitacion_id: str) -> Mapping[str, Any] | None:
        """El presupuesto que cargó la persona (`PUT /presupuesto`): `{partidas: {codigo:
        pu_clp}, cargado_en, archivo, autor}`, o None. `reiniciar` lo borra."""
        ...

    def guardar_presupuesto_cargado(self, licitacion_id: str,
                                    datos: Mapping[str, Any]) -> None:
        """Crea o reemplaza el presupuesto cargado de esa licitación."""
        ...

    def normalizaciones(self, licitacion_id: str) -> Mapping[str, Mapping[str, Any]]:
        """Correcciones de moneda/IVA de la persona, por clave de oferente. `reiniciar` las borra."""
        ...

    def guardar_normalizacion(self, licitacion_id: str, clave_oferente: str,
                              datos: Mapping[str, Any]) -> None:
        """Crea o reemplaza la corrección de moneda/IVA de ese oferente."""
        ...


def ahora_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class RepositorioMemoria:
    """Implementación en memoria. Cada escritura reemplaza el diccionario (no lo muta)."""

    def __init__(self) -> None:
        self._candado = threading.Lock()
        self._decisiones: dict[str, dict[str, EstadoHallazgo]] = {}
        self._adjudicaciones: dict[str, Adjudicacion] = {}
        self._sinonimos: dict[str, str] = {}
        # texto -> (autor, creado_en, texto_original, licitacion_origen)
        self._sinonimos_meta: dict[str, tuple[str | None, str, str | None, str | None]] = {}
        self._eventos: tuple[Mapping[str, Any], ...] = ()
        self._consultas: dict[tuple[str, str], Mapping[str, Any]] = {}
        self._respuestas_llm: dict[str, Mapping[str, Any]] = {}
        self._llamadas_llm: dict[str, int] = {}
        self._tokens_llm: dict[tuple[str, str], Mapping[str, int]] = {}
        self._corridas: dict[str, tuple[Mapping[str, Any], ...]] = {}
        self._subidas: dict[str, dict[str, Mapping[str, Any]]] = {}
        self._creadas: dict[str, Mapping[str, Any]] = {}
        self._consultas_oferente: dict[str, dict[str, Mapping[str, Any]]] = {}
        self._presupuestos: dict[str, Mapping[str, Any]] = {}
        self._versiones: dict[tuple[str, str], dict[int, Mapping[str, Any]]] = {}
        self._vigentes: dict[tuple[str, str], int] = {}
        self._rondas: dict[str, dict[int, Mapping[str, Any]]] = {}
        self._normalizaciones: dict[str, dict[str, Mapping[str, Any]]] = {}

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
            self._subidas = {k: v for k, v in self._subidas.items() if k != licitacion_id}
            self._consultas_oferente = {k: v for k, v in self._consultas_oferente.items()
                                        if k != licitacion_id}
            self._presupuestos = {k: v for k, v in self._presupuestos.items()
                                  if k != licitacion_id}
            self._versiones = {k: v for k, v in self._versiones.items()
                               if k[0] != licitacion_id}
            self._vigentes = {k: v for k, v in self._vigentes.items() if k[0] != licitacion_id}
            self._rondas = {k: v for k, v in self._rondas.items() if k != licitacion_id}
            self._normalizaciones = {k: v for k, v in self._normalizaciones.items()
                                     if k != licitacion_id}
            self._corridas = {k: v for k, v in self._corridas.items() if k != licitacion_id}

    def guardar_sinonimo(self, texto: str, codigo: str, autor: str | None = None,
                         licitacion_origen: str | None = None) -> None:
        clave = normalizar_texto(texto)
        with self._candado:
            self._sinonimos = {**self._sinonimos, clave: codigo}
            self._sinonimos_meta = {**self._sinonimos_meta,
                                    clave: (autor, ahora_iso(), texto.strip(), licitacion_origen)}

    def sinonimos_detalle(self) -> tuple[Mapping[str, Any], ...]:
        sinonimos, meta = self._sinonimos, self._sinonimos_meta
        vacio = (None, "", None, None)
        return tuple(MappingProxyType({"texto_normalizado": t, "codigo": c,
                                       "autor": meta.get(t, vacio)[0],
                                       "creado_en": meta.get(t, vacio)[1],
                                       "texto_original": meta.get(t, vacio)[2],
                                       "licitacion_origen": meta.get(t, vacio)[3]})
                     for t, c in sinonimos.items())

    def olvidar_sinonimos(self, textos: Iterable[str]) -> None:
        claves = {normalizar_texto(t) for t in textos}
        with self._candado:
            self._sinonimos = {k: v for k, v in self._sinonimos.items() if k not in claves}
            self._sinonimos_meta = {k: v for k, v in self._sinonimos_meta.items()
                                    if k not in claves}

    def consulta_guardada(self, licitacion_id: str, hallazgo_id: str) -> Mapping[str, Any] | None:
        return self._consultas.get((licitacion_id, hallazgo_id))

    def guardar_consulta(self, licitacion_id: str, hallazgo_id: str,
                         consulta: Mapping[str, Any]) -> None:
        with self._candado:  # la primera se queda, igual que en Postgres
            self._consultas = {(licitacion_id, hallazgo_id): MappingProxyType(dict(consulta)),
                               **self._consultas}

    def respuesta_llm(self, clave: str) -> Mapping[str, Any] | None:
        return self._respuestas_llm.get(clave)

    def guardar_respuesta_llm(self, clave: str, respuesta: Mapping[str, Any]) -> None:
        with self._candado:  # la primera se queda, igual que en Postgres
            self._respuestas_llm = {clave: MappingProxyType(dict(respuesta)),
                                    **self._respuestas_llm}

    def reservar_llamada_llm(self, dia: str, tope: int) -> bool:
        with self._candado:
            usadas = self._llamadas_llm.get(dia, 0)
            if usadas >= tope:
                return False
            self._llamadas_llm = {**self._llamadas_llm, dia: usadas + 1}
            return True

    def llamadas_llm(self, dia: str) -> int:
        return self._llamadas_llm.get(dia, 0)

    def sumar_tokens_llm(self, dia: str, modelo: str, entrada: int, salida: int,
                         cacheados: int) -> None:
        with self._candado:
            previo = self._tokens_llm.get((dia, modelo), {})
            nuevo = {"entrada": previo.get("entrada", 0) + entrada,
                     "salida": previo.get("salida", 0) + salida,
                     "cacheados": previo.get("cacheados", 0) + cacheados,
                     "llamadas": previo.get("llamadas", 0) + 1}
            self._tokens_llm = {**self._tokens_llm, (dia, modelo): MappingProxyType(nuevo)}

    def tokens_llm(self, dia: str | None = None) -> Mapping[str, Mapping[str, int]]:
        suma: dict[str, dict[str, int]] = {}
        for (d, modelo), fila in self._tokens_llm.items():
            if dia is not None and d != dia:
                continue
            previo = suma.get(modelo, {})
            suma = {**suma, modelo: {k: previo.get(k, 0) + v for k, v in fila.items()}}
        return suma

    def guardar_corrida(self, licitacion_id: str, corrida_id: str,
                        corrida: Mapping[str, Any]) -> None:
        with self._candado:
            previas = self._corridas.get(licitacion_id, ())
            nueva = MappingProxyType({**dict(corrida), "corrida_id": corrida_id})
            self._corridas = {**self._corridas, licitacion_id: (*previas, nueva)}

    def ultima_corrida(self, licitacion_id: str) -> Mapping[str, Any] | None:
        corridas = self._corridas.get(licitacion_id, ())
        return corridas[-1] if corridas else None

    def corridas(self, licitacion_id: str) -> tuple[Mapping[str, Any], ...]:
        return self._corridas.get(licitacion_id, ())

    def cotizaciones_subidas(self, licitacion_id: str) -> tuple[Mapping[str, Any], ...]:
        return tuple(self._subidas.get(licitacion_id, {}).values())

    def guardar_cotizacion_subida(self, licitacion_id: str, clave_oferente: str,
                                  cotizacion: Mapping[str, Any]) -> bool:
        with self._candado:  # el reemplazo conserva el lugar de llegada, igual que en Postgres
            previas = self._subidas.get(licitacion_id, {})
            nueva = MappingProxyType(dict(cotizacion))
            self._subidas = {**self._subidas,
                             licitacion_id: {**previas, clave_oferente: nueva}}
            return clave_oferente in previas

    def borrar_cotizacion_subida(self, licitacion_id: str, clave_oferente: str) -> None:
        with self._candado:
            previas = self._subidas.get(licitacion_id, {})
            self._subidas = {**self._subidas, licitacion_id: {
                k: v for k, v in previas.items() if k != clave_oferente}}

    def versiones_cotizacion(self, licitacion_id: str,
                             clave_oferente: str) -> tuple[Mapping[str, Any], ...]:
        guardadas = self._versiones.get((licitacion_id, clave_oferente), {})
        return tuple(guardadas[n] for n in sorted(guardadas))

    def guardar_version_cotizacion(self, licitacion_id: str, clave_oferente: str, numero: int,
                                   version: Mapping[str, Any]) -> None:
        clave = (licitacion_id, clave_oferente)
        with self._candado:
            previas = self._versiones.get(clave, {})
            self._versiones = {**self._versiones, clave: {
                **previas, numero: MappingProxyType({**dict(version), "numero": numero})}}

    def version_vigente(self, licitacion_id: str, clave_oferente: str) -> int | None:
        return self._vigentes.get((licitacion_id, clave_oferente))

    def marcar_version_vigente(self, licitacion_id: str, clave_oferente: str,
                               numero: int) -> None:
        with self._candado:
            self._vigentes = {**self._vigentes, (licitacion_id, clave_oferente): numero}

    def rondas(self, licitacion_id: str) -> tuple[Mapping[str, Any], ...]:
        guardadas = self._rondas.get(licitacion_id, {})
        return tuple(guardadas[n] for n in sorted(guardadas))

    def guardar_ronda(self, licitacion_id: str, numero: int, datos: Mapping[str, Any]) -> None:
        with self._candado:
            previas = self._rondas.get(licitacion_id, {})
            self._rondas = {**self._rondas, licitacion_id: {
                **previas, numero: MappingProxyType({**dict(datos), "numero": numero})}}

    def licitaciones_creadas(self) -> tuple[Mapping[str, Any], ...]:
        return tuple(self._creadas.values())

    def licitacion_creada(self, licitacion_id: str) -> Mapping[str, Any] | None:
        return self._creadas.get(licitacion_id)

    def guardar_licitacion_creada(self, licitacion_id: str, datos: Mapping[str, Any]) -> None:
        with self._candado:
            self._creadas = {**self._creadas, licitacion_id: MappingProxyType(dict(datos))}

    def borrar_licitacion_creada(self, licitacion_id: str) -> bool:
        if licitacion_id not in self._creadas:
            return False
        self.reiniciar(licitacion_id)
        with self._candado:
            self._creadas = {k: v for k, v in self._creadas.items() if k != licitacion_id}
            self._consultas = {k: v for k, v in self._consultas.items() if k[0] != licitacion_id}
            self._corridas = {k: v for k, v in self._corridas.items() if k != licitacion_id}
        return True

    def registrar_evento(self, evento: Mapping[str, Any]) -> None:
        with self._candado:
            self._eventos = (*self._eventos, MappingProxyType(dict(evento)))

    def eventos(self, licitacion_id: str | None = None) -> tuple[Mapping[str, Any], ...]:
        return tuple(e for e in self._eventos
                     if licitacion_id is None or e.get("licitacion_id") == licitacion_id)

    def consultas_oferente(self, licitacion_id: str) -> tuple[Mapping[str, Any], ...]:
        return tuple(self._consultas_oferente.get(licitacion_id, {}).values())

    def guardar_consulta_oferente(self, licitacion_id: str, hallazgo_id: str,
                                  datos: Mapping[str, Any]) -> None:
        with self._candado:
            previas = self._consultas_oferente.get(licitacion_id, {})
            self._consultas_oferente = {
                **self._consultas_oferente,
                licitacion_id: {**previas, hallazgo_id: MappingProxyType(dict(datos))}}

    def presupuesto_cargado(self, licitacion_id: str) -> Mapping[str, Any] | None:
        return self._presupuestos.get(licitacion_id)

    def guardar_presupuesto_cargado(self, licitacion_id: str,
                                    datos: Mapping[str, Any]) -> None:
        with self._candado:
            self._presupuestos = {**self._presupuestos,
                                  licitacion_id: MappingProxyType(dict(datos))}

    def normalizaciones(self, licitacion_id: str) -> Mapping[str, Mapping[str, Any]]:
        return dict(self._normalizaciones.get(licitacion_id, {}))

    def guardar_normalizacion(self, licitacion_id: str, clave_oferente: str,
                              datos: Mapping[str, Any]) -> None:
        with self._candado:
            previas = self._normalizaciones.get(licitacion_id, {})
            self._normalizaciones = {
                **self._normalizaciones,
                licitacion_id: {**previas, clave_oferente: MappingProxyType(dict(datos))}}
