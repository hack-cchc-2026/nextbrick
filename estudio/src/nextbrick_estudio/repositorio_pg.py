"""`Repositorio` sobre Postgres (Neon): decisiones, adjudicaciones, sinónimos y gasto del modelo.

Pensado para serverless (Vercel): cada operación pide una conexión al pool de la instancia
(`conexiones_pg`: reutiliza el socket, nunca los datos) y la devuelve al terminar.
Usar la URL *pooled* de Neon (`DATABASE_URL`, host con `-pooler`): pasa por PgBouncer en
modo transacción, por eso se desactivan las sentencias preparadas (`prepare_threshold=None`).
Las tablas (prefijo `estudio_`) se crean solas la primera vez, con `CREATE TABLE IF NOT EXISTS`.
Nunca se registra la DSN: lleva la contraseña.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Iterable, Iterator, Mapping
from contextlib import contextmanager
from datetime import datetime, timezone
from types import MappingProxyType
from typing import Any, get_args

import psycopg
from psycopg.types.json import Jsonb

from nextbrick_estudio.conexiones_pg import pool_de
from nextbrick_estudio.numeros import normalizar_texto
from nextbrick_estudio.repositorio import Adjudicacion, EstadoHallazgo

log = logging.getLogger(__name__)

TIEMPO_CONEXION_S = 5
ESTADOS_VALIDOS: frozenset[str] = frozenset(get_args(EstadoHallazgo))

ESQUEMA = (
    """
    CREATE TABLE IF NOT EXISTS estudio_decisiones (
        licitacion_id  text        NOT NULL,
        hallazgo_id    text        NOT NULL,
        estado         text        NOT NULL
            CHECK (estado IN ('pendiente', 'confirmada', 'descartada')),
        actualizado_en timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY (licitacion_id, hallazgo_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS estudio_adjudicaciones (
        licitacion_id text        PRIMARY KEY,
        oferente      text        NOT NULL,
        registrada_en text        NOT NULL,
        actualizado_en timestamptz NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS estudio_sinonimos (
        texto_normalizado text        PRIMARY KEY,
        codigo            text        NOT NULL,
        creado_en         timestamptz NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS estudio_consultas (
        licitacion_id text        NOT NULL,
        hallazgo_id   text        NOT NULL,
        respuesta     jsonb       NOT NULL,
        creado_en     timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY (licitacion_id, hallazgo_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS estudio_llm_respuestas (
        clave     text        PRIMARY KEY,
        respuesta jsonb       NOT NULL,
        creado_en timestamptz NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS estudio_llm_uso (
        dia            date        PRIMARY KEY,
        llamadas       integer     NOT NULL DEFAULT 0,
        actualizado_en timestamptz NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS estudio_llm_tokens (
        dia            date        NOT NULL,
        modelo         text        NOT NULL,
        entrada        bigint      NOT NULL DEFAULT 0,
        salida         bigint      NOT NULL DEFAULT 0,
        cacheados      bigint      NOT NULL DEFAULT 0,
        llamadas       integer     NOT NULL DEFAULT 0,
        actualizado_en timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY (dia, modelo)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS estudio_corridas (
        corrida_id    text        PRIMARY KEY,
        licitacion_id text        NOT NULL,
        datos         jsonb       NOT NULL,
        creado_en     timestamptz NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS estudio_corridas_licitacion
        ON estudio_corridas (licitacion_id, creado_en DESC)
    """,
    """
    CREATE TABLE IF NOT EXISTS estudio_cotizaciones_subidas (
        licitacion_id  text        NOT NULL,
        clave_oferente text        NOT NULL,
        datos          jsonb       NOT NULL,
        creado_en      timestamptz NOT NULL DEFAULT now(),
        actualizado_en timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY (licitacion_id, clave_oferente)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS estudio_licitaciones_creadas (
        licitacion_id text        PRIMARY KEY,
        datos         jsonb       NOT NULL,
        creado_en     timestamptz NOT NULL DEFAULT now()
    )
    """,

    "ALTER TABLE estudio_sinonimos ADD COLUMN IF NOT EXISTS autor text",
    "ALTER TABLE estudio_sinonimos ADD COLUMN IF NOT EXISTS texto_original text",
    "ALTER TABLE estudio_sinonimos ADD COLUMN IF NOT EXISTS licitacion_origen text",
    "ALTER TABLE estudio_adjudicaciones ADD COLUMN IF NOT EXISTS criterio text",
    """
    CREATE TABLE IF NOT EXISTS estudio_auditoria (
        id            bigserial   PRIMARY KEY,
        fecha         timestamptz NOT NULL DEFAULT now(),
        licitacion_id text,
        accion        text        NOT NULL,
        objetivo      text,
        antes         jsonb,
        despues       jsonb,
        autor         text        NOT NULL
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS estudio_auditoria_licitacion
        ON estudio_auditoria (licitacion_id, id)
    """,
    """
    CREATE TABLE IF NOT EXISTS estudio_consultas_oferente (
        licitacion_id  text        NOT NULL,
        hallazgo_id    text        NOT NULL,
        datos          jsonb       NOT NULL,
        creado_en      timestamptz NOT NULL DEFAULT now(),
        actualizado_en timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY (licitacion_id, hallazgo_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS estudio_presupuestos (
        licitacion_id  text        PRIMARY KEY,
        datos          jsonb       NOT NULL,
        actualizado_en timestamptz NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS estudio_cotizacion_versiones (
        licitacion_id  text        NOT NULL,
        clave_oferente text        NOT NULL,
        numero         integer     NOT NULL CHECK (numero > 0),
        datos          jsonb       NOT NULL,
        creado_en      timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY (licitacion_id, clave_oferente, numero)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS estudio_cotizacion_vigente (
        licitacion_id  text        NOT NULL,
        clave_oferente text        NOT NULL,
        numero         integer     NOT NULL,
        actualizado_en timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY (licitacion_id, clave_oferente)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS estudio_rondas (
        licitacion_id  text        NOT NULL,
        numero         integer     NOT NULL CHECK (numero > 0),
        datos          jsonb       NOT NULL,
        creado_en      timestamptz NOT NULL DEFAULT now(),
        actualizado_en timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY (licitacion_id, numero)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS estudio_normalizaciones (
        licitacion_id  text        NOT NULL,
        clave_oferente text        NOT NULL,
        datos          jsonb       NOT NULL,
        actualizado_en timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY (licitacion_id, clave_oferente)
    )
    """,
)

# Al borrar una licitación creada se borra todo lo que cuelga de ella.
TABLAS_DE_LICITACION = ("estudio_decisiones", "estudio_adjudicaciones",
                        "estudio_cotizaciones_subidas", "estudio_consultas", "estudio_corridas",
                        "estudio_consultas_oferente", "estudio_presupuestos",
                        "estudio_cotizacion_versiones", "estudio_cotizacion_vigente",
                        "estudio_rondas", "estudio_normalizaciones")
# Versiones de cotización y rondas de mejor oferta: `reiniciar` también las borra.
TABLAS_VERSIONES = ("estudio_cotizacion_versiones", "estudio_cotizacion_vigente",
                    "estudio_rondas")


class ErrorPersistencia(RuntimeError):
    """La base no respondió o rechazó la operación. El mensaje no incluye la DSN."""


def validar_estado(estado: str) -> EstadoHallazgo:
    if estado not in ESTADOS_VALIDOS:
        raise ValueError(f"Estado de hallazgo inválido: {estado!r}. "
                         f"Válidos: {sorted(ESTADOS_VALIDOS)}")
    return estado  # type: ignore[return-value]


def _no_vacio(nombre: str, valor: str) -> str:
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError(f"{nombre} no puede estar vacío")
    return valor


def _iso(fecha: datetime | None) -> str:
    if fecha is None:
        return ""
    return fecha.astimezone(timezone.utc).isoformat(timespec="seconds")


class RepositorioPostgres:
    """Implementación de `Repositorio` con conexiones cortas por llamada."""

    def __init__(self, dsn: str, tiempo_conexion_s: int = TIEMPO_CONEXION_S) -> None:
        if not dsn:
            raise ValueError("Falta la DSN de Postgres")
        self._dsn = dsn
        self._tiempo_conexion_s = tiempo_conexion_s
        self._esquema_listo = False
        self._candado = threading.Lock()

    def __repr__(self) -> str:  # nunca mostrar la DSN
        return "RepositorioPostgres(dsn=***)"

    # --- infraestructura -------------------------------------------------

    @contextmanager
    def _conexion(self) -> Iterator[psycopg.Connection]:
        self._asegurar_esquema()
        with self._conectar() as conexion:
            yield conexion

    @contextmanager
    def _conectar(self) -> Iterator[psycopg.Connection]:
        pool = pool_de(self._dsn, self._tiempo_conexion_s)
        try:
            conexion = pool.prestar()
        except psycopg.Error as error:
            log.error("No se pudo conectar a Postgres (%s)", type(error).__name__)
            raise ErrorPersistencia("No se pudo conectar a la base de datos") from error
        try:
            yield conexion
        except psycopg.Error as error:
            log.error("Error de Postgres en el repositorio del estudio (%s: %s)",
                      type(error).__name__, getattr(error, "sqlstate", None))
            raise ErrorPersistencia("La base de datos rechazó la operación") from error
        finally:
            pool.devolver(conexion)

    def _asegurar_esquema(self) -> None:
        if self._esquema_listo:
            return
        with self._candado:
            if self._esquema_listo:
                return
            with self._conectar() as conexion, conexion.transaction():
                # Una sola ida y vuelta (sin parámetros psycopg acepta varias sentencias).
                conexion.execute(";\n".join(s.strip() for s in ESQUEMA))
            self._esquema_listo = True

    def verificar(self) -> None:
        """Conecta, crea las tablas si faltan y hace un `SELECT 1`. Lanza `ErrorPersistencia`."""
        with self._conexion() as conexion:
            conexion.execute("SELECT 1")

    # --- decisiones ------------------------------------------------------

    def decisiones(self, licitacion_id: str) -> Mapping[str, EstadoHallazgo]:
        with self._conexion() as conexion:
            filas = conexion.execute(
                "SELECT hallazgo_id, estado FROM estudio_decisiones WHERE licitacion_id = %s",
                (licitacion_id,),
            ).fetchall()
        return MappingProxyType({hallazgo: estado for hallazgo, estado in filas})

    def guardar_decision(self, licitacion_id: str, hallazgo_id: str,
                         estado: EstadoHallazgo) -> None:
        _no_vacio("licitacion_id", licitacion_id)
        _no_vacio("hallazgo_id", hallazgo_id)
        validar_estado(estado)
        with self._conexion() as conexion:
            conexion.execute(
                """
                INSERT INTO estudio_decisiones (licitacion_id, hallazgo_id, estado)
                VALUES (%s, %s, %s)
                ON CONFLICT (licitacion_id, hallazgo_id)
                DO UPDATE SET estado = EXCLUDED.estado, actualizado_en = now()
                """,
                (licitacion_id, hallazgo_id, estado),
            )

    # --- adjudicaciones --------------------------------------------------

    def adjudicacion(self, licitacion_id: str) -> Adjudicacion | None:
        with self._conexion() as conexion:
            fila = conexion.execute(
                "SELECT licitacion_id, oferente, registrada_en, criterio FROM estudio_adjudicaciones "
                "WHERE licitacion_id = %s",
                (licitacion_id,),
            ).fetchone()
        if fila is None:
            return None
        licitacion, oferente, registrada_en, criterio = fila
        return Adjudicacion(licitacion=licitacion, oferente=oferente,
                            registrada_en=registrada_en, criterio=criterio)

    def guardar_adjudicacion(self, adjudicacion: Adjudicacion) -> None:
        _no_vacio("licitacion", adjudicacion.licitacion)
        _no_vacio("oferente", adjudicacion.oferente)
        with self._conexion() as conexion:
            conexion.execute(
                """
                INSERT INTO estudio_adjudicaciones
                    (licitacion_id, oferente, registrada_en, criterio)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (licitacion_id)
                DO UPDATE SET oferente = EXCLUDED.oferente,
                              registrada_en = EXCLUDED.registrada_en,
                              criterio = EXCLUDED.criterio,
                              actualizado_en = now()
                """,
                (adjudicacion.licitacion, adjudicacion.oferente, adjudicacion.registrada_en,
                 adjudicacion.criterio),
            )

    def reiniciar(self, licitacion_id: str) -> None:
        _no_vacio("licitacion_id", licitacion_id)
        with self._conexion() as conexion, conexion.transaction():
            conexion.execute("DELETE FROM estudio_decisiones WHERE licitacion_id = %s",
                             (licitacion_id,))
            conexion.execute("DELETE FROM estudio_adjudicaciones WHERE licitacion_id = %s",
                             (licitacion_id,))
            conexion.execute("DELETE FROM estudio_cotizaciones_subidas WHERE licitacion_id = %s",
                             (licitacion_id,))
            conexion.execute("DELETE FROM estudio_consultas_oferente WHERE licitacion_id = %s",
                             (licitacion_id,))
            conexion.execute("DELETE FROM estudio_presupuestos WHERE licitacion_id = %s",
                             (licitacion_id,))
            for tabla in TABLAS_VERSIONES:  # nombres fijos de este módulo, no del usuario
                conexion.execute(f"DELETE FROM {tabla} WHERE licitacion_id = %s",
                                 (licitacion_id,))
            conexion.execute("DELETE FROM estudio_normalizaciones WHERE licitacion_id = %s",
                             (licitacion_id,))
            conexion.execute("DELETE FROM estudio_corridas WHERE licitacion_id = %s",
                             (licitacion_id,))

    # --- sinónimos -------------------------------------------------------

    def sinonimos_aprendidos(self) -> Mapping[str, str]:
        with self._conexion() as conexion:
            filas = conexion.execute(
                "SELECT texto_normalizado, codigo FROM estudio_sinonimos"
            ).fetchall()
        return MappingProxyType({texto: codigo for texto, codigo in filas})

    def guardar_sinonimo(self, texto: str, codigo: str, autor: str | None = None,
                         licitacion_origen: str | None = None) -> None:
        clave = normalizar_texto(_no_vacio("texto", texto))
        _no_vacio("texto normalizado", clave)
        _no_vacio("codigo", codigo)
        with self._conexion() as conexion:
            conexion.execute(
                """
                INSERT INTO estudio_sinonimos
                    (texto_normalizado, codigo, autor, texto_original, licitacion_origen)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (texto_normalizado) DO UPDATE
                    SET codigo = EXCLUDED.codigo, autor = EXCLUDED.autor, creado_en = now(),
                        texto_original = EXCLUDED.texto_original,
                        licitacion_origen = EXCLUDED.licitacion_origen
                """,
                (clave, codigo, autor, texto.strip(), licitacion_origen),
            )

    def sinonimos_detalle(self) -> tuple[Mapping[str, Any], ...]:
        with self._conexion() as conexion:
            filas = conexion.execute(
                "SELECT texto_normalizado, codigo, autor, creado_en, texto_original, "
                "licitacion_origen FROM estudio_sinonimos ORDER BY creado_en, texto_normalizado"
            ).fetchall()
        return tuple(MappingProxyType({"texto_normalizado": t, "codigo": c, "autor": a,
                                       "creado_en": _iso(f), "texto_original": o,
                                       "licitacion_origen": lo})
                     for t, c, a, f, o, lo in filas)

    def olvidar_sinonimos(self, textos: Iterable[str]) -> None:
        claves = sorted({normalizar_texto(t) for t in textos if t and t.strip()})
        if not claves:
            return
        with self._conexion() as conexion:
            conexion.execute("DELETE FROM estudio_sinonimos WHERE texto_normalizado = ANY(%s)",
                             (claves,))

    # --- gasto del modelo ------------------------------------------------

    def consulta_guardada(self, licitacion_id: str, hallazgo_id: str) -> Mapping[str, Any] | None:
        with self._conexion() as conexion:
            fila = conexion.execute(
                "SELECT respuesta FROM estudio_consultas "
                "WHERE licitacion_id = %s AND hallazgo_id = %s",
                (licitacion_id, hallazgo_id),
            ).fetchone()
        return MappingProxyType(fila[0]) if fila else None

    def guardar_consulta(self, licitacion_id: str, hallazgo_id: str,
                         consulta: Mapping[str, Any]) -> None:
        _no_vacio("licitacion_id", licitacion_id)
        _no_vacio("hallazgo_id", hallazgo_id)
        with self._conexion() as conexion:
            conexion.execute(
                """
                INSERT INTO estudio_consultas (licitacion_id, hallazgo_id, respuesta)
                VALUES (%s, %s, %s)
                ON CONFLICT (licitacion_id, hallazgo_id) DO NOTHING
                """,
                (licitacion_id, hallazgo_id, Jsonb(dict(consulta))),
            )

    def respuesta_llm(self, clave: str) -> Mapping[str, Any] | None:
        with self._conexion() as conexion:
            fila = conexion.execute(
                "SELECT respuesta FROM estudio_llm_respuestas WHERE clave = %s", (clave,),
            ).fetchone()
        return MappingProxyType(fila[0]) if fila else None

    def guardar_respuesta_llm(self, clave: str, respuesta: Mapping[str, Any]) -> None:
        _no_vacio("clave", clave)
        with self._conexion() as conexion:
            conexion.execute(
                """
                INSERT INTO estudio_llm_respuestas (clave, respuesta) VALUES (%s, %s)
                ON CONFLICT (clave) DO NOTHING
                """,
                (clave, Jsonb(dict(respuesta))),
            )

    def reservar_llamada_llm(self, dia: str, tope: int) -> bool:
        if tope <= 0:
            return False
        with self._conexion() as conexion:
            fila = conexion.execute(
                """
                INSERT INTO estudio_llm_uso (dia, llamadas) VALUES (%s, 1)
                ON CONFLICT (dia) DO UPDATE
                    SET llamadas = estudio_llm_uso.llamadas + 1, actualizado_en = now()
                    WHERE estudio_llm_uso.llamadas < %s
                RETURNING llamadas
                """,
                (dia, tope),
            ).fetchone()
        return fila is not None

    def llamadas_llm(self, dia: str) -> int:
        with self._conexion() as conexion:
            fila = conexion.execute(
                "SELECT llamadas FROM estudio_llm_uso WHERE dia = %s", (dia,),
            ).fetchone()
        return int(fila[0]) if fila else 0

    def sumar_tokens_llm(self, dia: str, modelo: str, entrada: int, salida: int,
                         cacheados: int) -> None:
        _no_vacio("modelo", modelo)
        with self._conexion() as conexion:
            conexion.execute(
                """
                INSERT INTO estudio_llm_tokens (dia, modelo, entrada, salida, cacheados, llamadas)
                VALUES (%s, %s, %s, %s, %s, 1)
                ON CONFLICT (dia, modelo) DO UPDATE SET
                    entrada = estudio_llm_tokens.entrada + EXCLUDED.entrada,
                    salida = estudio_llm_tokens.salida + EXCLUDED.salida,
                    cacheados = estudio_llm_tokens.cacheados + EXCLUDED.cacheados,
                    llamadas = estudio_llm_tokens.llamadas + 1,
                    actualizado_en = now()
                """,
                (dia, modelo, entrada, salida, cacheados),
            )

    def tokens_llm(self, dia: str | None = None) -> Mapping[str, Mapping[str, int]]:
        filtro, parametros = ("WHERE dia = %s", (dia,)) if dia is not None else ("", ())
        with self._conexion() as conexion:
            filas = conexion.execute(
                f"""
                SELECT modelo, sum(entrada), sum(salida), sum(cacheados), sum(llamadas)
                FROM estudio_llm_tokens {filtro} GROUP BY modelo
                """,
                parametros,
            ).fetchall()
        return {modelo: {"entrada": int(e), "salida": int(s), "cacheados": int(c),
                         "llamadas": int(n)}
                for modelo, e, s, c, n in filas}

    # --- corridas del agente ---------------------------------------------

    def guardar_corrida(self, licitacion_id: str, corrida_id: str,
                        corrida: Mapping[str, Any]) -> None:
        _no_vacio("licitacion_id", licitacion_id)
        _no_vacio("corrida_id", corrida_id)
        with self._conexion() as conexion:
            conexion.execute(
                """
                INSERT INTO estudio_corridas (corrida_id, licitacion_id, datos)
                VALUES (%s, %s, %s) ON CONFLICT (corrida_id) DO NOTHING
                """,
                (corrida_id, licitacion_id, Jsonb({**dict(corrida), "corrida_id": corrida_id})),
            )

    def ultima_corrida(self, licitacion_id: str) -> Mapping[str, Any] | None:
        with self._conexion() as conexion:
            fila = conexion.execute(
                "SELECT datos FROM estudio_corridas WHERE licitacion_id = %s "
                "ORDER BY creado_en DESC LIMIT 1", (licitacion_id,),
            ).fetchone()
        return MappingProxyType(fila[0]) if fila else None

    def corridas(self, licitacion_id: str) -> tuple[Mapping[str, Any], ...]:
        with self._conexion() as conexion:
            filas = conexion.execute(
                "SELECT datos FROM estudio_corridas WHERE licitacion_id = %s "
                "ORDER BY creado_en", (licitacion_id,),
            ).fetchall()
        return tuple(MappingProxyType(f[0]) for f in filas)

    # --- cotizaciones subidas desde la web ------------------------------------

    def cotizaciones_subidas(self, licitacion_id: str) -> tuple[Mapping[str, Any], ...]:
        with self._conexion() as conexion:
            filas = conexion.execute(
                "SELECT datos FROM estudio_cotizaciones_subidas WHERE licitacion_id = %s "
                "ORDER BY creado_en, clave_oferente", (licitacion_id,),
            ).fetchall()
        return tuple(MappingProxyType(fila[0]) for fila in filas)

    def guardar_cotizacion_subida(self, licitacion_id: str, clave_oferente: str,
                                  cotizacion: Mapping[str, Any]) -> bool:
        _no_vacio("licitacion_id", licitacion_id)
        _no_vacio("clave_oferente", clave_oferente)
        with self._conexion() as conexion:
            fila = conexion.execute(
                """
                INSERT INTO estudio_cotizaciones_subidas (licitacion_id, clave_oferente, datos)
                VALUES (%s, %s, %s)
                ON CONFLICT (licitacion_id, clave_oferente)
                DO UPDATE SET datos = EXCLUDED.datos, actualizado_en = now()
                RETURNING (xmax <> 0) AS reemplazo
                """,
                (licitacion_id, clave_oferente, Jsonb(dict(cotizacion))),
            ).fetchone()
        return bool(fila and fila[0])

    def borrar_cotizacion_subida(self, licitacion_id: str, clave_oferente: str) -> None:
        with self._conexion() as conexion:
            conexion.execute(
                "DELETE FROM estudio_cotizaciones_subidas "
                "WHERE licitacion_id = %s AND clave_oferente = %s",
                (licitacion_id, clave_oferente))

    # --- versiones de cotización y rondas de mejor oferta ----------------------

    def versiones_cotizacion(self, licitacion_id: str,
                             clave_oferente: str) -> tuple[Mapping[str, Any], ...]:
        with self._conexion() as conexion:
            filas = conexion.execute(
                "SELECT numero, datos FROM estudio_cotizacion_versiones "
                "WHERE licitacion_id = %s AND clave_oferente = %s ORDER BY numero",
                (licitacion_id, clave_oferente)).fetchall()
        return tuple(MappingProxyType({**fila[1], "numero": fila[0]}) for fila in filas)

    def guardar_version_cotizacion(self, licitacion_id: str, clave_oferente: str, numero: int,
                                   version: Mapping[str, Any]) -> None:
        _no_vacio("licitacion_id", licitacion_id)
        _no_vacio("clave_oferente", clave_oferente)
        with self._conexion() as conexion:
            conexion.execute(
                """
                INSERT INTO estudio_cotizacion_versiones
                    (licitacion_id, clave_oferente, numero, datos)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (licitacion_id, clave_oferente, numero)
                DO UPDATE SET datos = EXCLUDED.datos
                """,
                (licitacion_id, clave_oferente, numero,
                 Jsonb({**dict(version), "numero": numero})))

    def version_vigente(self, licitacion_id: str, clave_oferente: str) -> int | None:
        with self._conexion() as conexion:
            fila = conexion.execute(
                "SELECT numero FROM estudio_cotizacion_vigente "
                "WHERE licitacion_id = %s AND clave_oferente = %s",
                (licitacion_id, clave_oferente)).fetchone()
        return int(fila[0]) if fila else None

    def marcar_version_vigente(self, licitacion_id: str, clave_oferente: str,
                               numero: int) -> None:
        _no_vacio("licitacion_id", licitacion_id)
        _no_vacio("clave_oferente", clave_oferente)
        with self._conexion() as conexion:
            conexion.execute(
                """
                INSERT INTO estudio_cotizacion_vigente (licitacion_id, clave_oferente, numero)
                VALUES (%s, %s, %s)
                ON CONFLICT (licitacion_id, clave_oferente)
                DO UPDATE SET numero = EXCLUDED.numero, actualizado_en = now()
                """,
                (licitacion_id, clave_oferente, numero))

    def rondas(self, licitacion_id: str) -> tuple[Mapping[str, Any], ...]:
        with self._conexion() as conexion:
            filas = conexion.execute(
                "SELECT numero, datos FROM estudio_rondas WHERE licitacion_id = %s "
                "ORDER BY numero", (licitacion_id,)).fetchall()
        return tuple(MappingProxyType({**fila[1], "numero": fila[0]}) for fila in filas)

    def guardar_ronda(self, licitacion_id: str, numero: int, datos: Mapping[str, Any]) -> None:
        _no_vacio("licitacion_id", licitacion_id)
        with self._conexion() as conexion:
            conexion.execute(
                """
                INSERT INTO estudio_rondas (licitacion_id, numero, datos) VALUES (%s, %s, %s)
                ON CONFLICT (licitacion_id, numero)
                DO UPDATE SET datos = EXCLUDED.datos, actualizado_en = now()
                """,
                (licitacion_id, numero, Jsonb({**dict(datos), "numero": numero})))

    # --- licitaciones creadas desde la web ------------------------------------

    def licitaciones_creadas(self) -> tuple[Mapping[str, Any], ...]:
        with self._conexion() as conexion:
            filas = conexion.execute(
                "SELECT datos FROM estudio_licitaciones_creadas "
                "ORDER BY creado_en, licitacion_id").fetchall()
        return tuple(MappingProxyType(fila[0]) for fila in filas)

    def licitacion_creada(self, licitacion_id: str) -> Mapping[str, Any] | None:
        with self._conexion() as conexion:
            fila = conexion.execute(
                "SELECT datos FROM estudio_licitaciones_creadas WHERE licitacion_id = %s",
                (licitacion_id,)).fetchone()
        return MappingProxyType(fila[0]) if fila else None

    def guardar_licitacion_creada(self, licitacion_id: str, datos: Mapping[str, Any]) -> None:
        _no_vacio("licitacion_id", licitacion_id)
        with self._conexion() as conexion:
            conexion.execute(
                """
                INSERT INTO estudio_licitaciones_creadas (licitacion_id, datos) VALUES (%s, %s)
                ON CONFLICT (licitacion_id) DO UPDATE SET datos = EXCLUDED.datos
                """,
                (licitacion_id, Jsonb(dict(datos))))

    def borrar_licitacion_creada(self, licitacion_id: str) -> bool:
        _no_vacio("licitacion_id", licitacion_id)
        with self._conexion() as conexion, conexion.transaction():
            fila = conexion.execute(
                "DELETE FROM estudio_licitaciones_creadas WHERE licitacion_id = %s "
                "RETURNING licitacion_id", (licitacion_id,)).fetchone()
            if fila is None:
                return False
            for tabla in TABLAS_DE_LICITACION:  # nombres fijos de este módulo, no del usuario
                conexion.execute(f"DELETE FROM {tabla} WHERE licitacion_id = %s",
                                 (licitacion_id,))
        return True

    # --- auditoría ------------------------------------------------------------

    def registrar_evento(self, evento: Mapping[str, Any]) -> None:
        _no_vacio("accion", evento.get("accion", ""))
        _no_vacio("autor", evento.get("autor", ""))
        with self._conexion() as conexion:
            conexion.execute(
                """
                INSERT INTO estudio_auditoria
                    (fecha, licitacion_id, accion, objetivo, antes, despues, autor)
                VALUES (COALESCE(%s::timestamptz, now()), %s, %s, %s, %s, %s, %s)
                """,
                (evento.get("fecha"), evento.get("licitacion_id"), evento["accion"],
                 evento.get("objetivo"), Jsonb(evento.get("antes")),
                 Jsonb(evento.get("despues")), evento["autor"]),
            )

    def eventos(self, licitacion_id: str | None = None) -> tuple[Mapping[str, Any], ...]:
        consulta = ("SELECT fecha, licitacion_id, accion, objetivo, antes, despues, autor "
                    "FROM estudio_auditoria")
        with self._conexion() as conexion:
            if licitacion_id is None:
                filas = conexion.execute(consulta + " ORDER BY id").fetchall()
            else:
                filas = conexion.execute(consulta + " WHERE licitacion_id = %s ORDER BY id",
                                         (licitacion_id,)).fetchall()
        claves = ("fecha", "licitacion_id", "accion", "objetivo", "antes", "despues", "autor")
        return tuple(MappingProxyType({**dict(zip(claves, fila)), "fecha": _iso(fila[0])})
                     for fila in filas)

    # --- ciclo de la consulta al oferente --------------------------------------

    def consultas_oferente(self, licitacion_id: str) -> tuple[Mapping[str, Any], ...]:
        with self._conexion() as conexion:
            filas = conexion.execute(
                "SELECT datos FROM estudio_consultas_oferente WHERE licitacion_id = %s "
                "ORDER BY creado_en, hallazgo_id", (licitacion_id,),
            ).fetchall()
        return tuple(MappingProxyType(fila[0]) for fila in filas)

    def guardar_consulta_oferente(self, licitacion_id: str, hallazgo_id: str,
                                  datos: Mapping[str, Any]) -> None:
        _no_vacio("licitacion_id", licitacion_id)
        _no_vacio("hallazgo_id", hallazgo_id)
        with self._conexion() as conexion:
            conexion.execute(
                """
                INSERT INTO estudio_consultas_oferente (licitacion_id, hallazgo_id, datos)
                VALUES (%s, %s, %s)
                ON CONFLICT (licitacion_id, hallazgo_id)
                DO UPDATE SET datos = EXCLUDED.datos, actualizado_en = now()
                """,
                (licitacion_id, hallazgo_id, Jsonb(dict(datos))),
            )

    # --- presupuesto cargado -------------------------------------------------

    def presupuesto_cargado(self, licitacion_id: str) -> Mapping[str, Any] | None:
        with self._conexion() as conexion:
            fila = conexion.execute(
                "SELECT datos FROM estudio_presupuestos WHERE licitacion_id = %s",
                (licitacion_id,)).fetchone()
        return MappingProxyType(fila[0]) if fila else None

    def guardar_presupuesto_cargado(self, licitacion_id: str,
                                    datos: Mapping[str, Any]) -> None:
        _no_vacio("licitacion_id", licitacion_id)
        with self._conexion() as conexion:
            conexion.execute(
                """
                INSERT INTO estudio_presupuestos (licitacion_id, datos) VALUES (%s, %s)
                ON CONFLICT (licitacion_id)
                DO UPDATE SET datos = EXCLUDED.datos, actualizado_en = now()
                """,
                (licitacion_id, Jsonb(dict(datos))))

    def normalizaciones(self, licitacion_id: str) -> Mapping[str, Mapping[str, Any]]:
        with self._conexion() as conexion:
            filas = conexion.execute(
                "SELECT clave_oferente, datos FROM estudio_normalizaciones "
                "WHERE licitacion_id = %s", (licitacion_id,),
            ).fetchall()
        return MappingProxyType({clave: MappingProxyType(datos) for clave, datos in filas})

    def guardar_normalizacion(self, licitacion_id: str, clave_oferente: str,
                              datos: Mapping[str, Any]) -> None:
        _no_vacio("licitacion_id", licitacion_id)
        _no_vacio("clave_oferente", clave_oferente)
        with self._conexion() as conexion:
            conexion.execute(
                """
                INSERT INTO estudio_normalizaciones (licitacion_id, clave_oferente, datos)
                VALUES (%s, %s, %s)
                ON CONFLICT (licitacion_id, clave_oferente)
                DO UPDATE SET datos = EXCLUDED.datos, actualizado_en = now()
                """,
                (licitacion_id, clave_oferente, Jsonb(dict(datos))),
            )
