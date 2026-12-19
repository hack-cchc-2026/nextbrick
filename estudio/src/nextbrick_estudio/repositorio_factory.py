"""Elige dónde guardar el estado del estudio: Postgres (Neon) si hay `DATABASE_URL`, si no memoria.

La memoria se pierde al reiniciar (y en serverless, entre instancias), por eso se avisa en el log.
Nunca se registra la DSN.
"""

from __future__ import annotations

import logging
import os

from nextbrick_estudio.repositorio import Repositorio, RepositorioMemoria

log = logging.getLogger(__name__)

VARIABLE_DSN = "DATABASE_URL"


def crear_repositorio(dsn: str | None = None) -> Repositorio:
    """Postgres si `dsn` (o `DATABASE_URL`) existe y responde; si no, `RepositorioMemoria`."""
    dsn = dsn if dsn is not None else os.environ.get(VARIABLE_DSN, "").strip()
    if not dsn:
        log.warning("Sin %s: el estudio guarda decisiones en memoria (se pierden al reiniciar)",
                    VARIABLE_DSN)
        return RepositorioMemoria()
    try:
        from nextbrick_estudio.repositorio_pg import ErrorPersistencia, RepositorioPostgres
    except ImportError:
        log.warning("%s está definida pero falta psycopg: se usa memoria", VARIABLE_DSN)
        return RepositorioMemoria()
    repositorio = RepositorioPostgres(dsn)
    try:
        repositorio.verificar()
    except ErrorPersistencia as error:
        log.warning("Postgres no responde (%s): el estudio guarda decisiones en memoria",
                    type(error.__cause__).__name__)
        return RepositorioMemoria()
    log.info("El estudio guarda decisiones en Postgres")
    return repositorio
