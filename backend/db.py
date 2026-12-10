"""
Camada de acesso e schema PostgreSQL (Etapa 1 da migração de persistência).

Mantém compatibilidade com o modo ``file`` padrão enquanto fornece pool de
conexões, inicialização idempotente de schema e operações CRUD para artefatos
de sessão e candidaturas quando ``STORAGE_BACKEND=postgres``.
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

import config
from logging_config import get_logger


logger = get_logger(__name__)

_pool: ConnectionPool | None = None

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS session_artifacts (
    session_id TEXT NOT NULL REFERENCES sessions(session_id) ON DELETE CASCADE,
    artifact_key TEXT NOT NULL,
    content TEXT NOT NULL,
    content_type TEXT NOT NULL DEFAULT 'text/markdown',
    sha256 TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'current',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (session_id, artifact_key)
);

CREATE INDEX IF NOT EXISTS idx_session_artifacts_session_id
    ON session_artifacts (session_id);

CREATE TABLE IF NOT EXISTS applications (
    id TEXT NOT NULL,
    session_id TEXT NOT NULL REFERENCES sessions(session_id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    company TEXT NOT NULL DEFAULT '',
    location TEXT NOT NULL DEFAULT '',
    salary TEXT NOT NULL DEFAULT '',
    url TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'saved',
    notes TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (session_id, id)
);

CREATE INDEX IF NOT EXISTS idx_applications_session_status
    ON applications (session_id, status);
"""


def init_pool(
    database_url: str | None = None,
    min_size: int = 1,
    max_size: int = 10,
) -> ConnectionPool:
    """Inicializa o pool de conexões PostgreSQL (idempotente)."""
    global _pool
    if _pool is not None:
        return _pool

    conninfo = (database_url if database_url is not None else config.DATABASE_URL).strip()
    if not conninfo:
        raise ValueError("DATABASE_URL não configurada para o backend PostgreSQL.")

    _pool = ConnectionPool(
        conninfo=conninfo,
        min_size=min_size,
        max_size=max_size,
        kwargs={"row_factory": dict_row},
        open=True,
    )
    logger.info(
        "Pool PostgreSQL inicializado",
        extra={"event": "postgres_pool_initialized", "min_size": min_size, "max_size": max_size},
    )
    return _pool


def close_pool() -> None:
    """Fecha o pool de conexões PostgreSQL, se ativo."""
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None
        logger.info("Pool PostgreSQL encerrado", extra={"event": "postgres_pool_closed"})


@contextmanager
def get_connection() -> Iterator[Any]:
    """Obtém uma conexão do pool ativo."""
    if _pool is None:
        raise RuntimeError("Pool PostgreSQL não inicializado. Chame init_pool() antes.")
    with _pool.connection() as conn:
        yield conn


def ensure_schema() -> None:
    """Cria as tabelas e índices base de forma idempotente."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(SCHEMA_SQL)
        conn.commit()
    logger.info("Schema PostgreSQL verificado", extra={"event": "postgres_schema_ready"})


def db_healthcheck() -> dict[str, str]:
    """Verifica conectividade básica com o PostgreSQL."""
    if _pool is None:
        return {"status": "uninitialized"}
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1 AS ok")
                cur.fetchone()
        return {"status": "ok"}
    except Exception as exc:
        logger.warning(
            "Falha no healthcheck do PostgreSQL",
            extra={"event": "postgres_healthcheck_failed", "error_type": type(exc).__name__},
        )
        return {"status": "error", "detail": type(exc).__name__}


def upsert_artifact(
    session_id: str,
    artifact_key: str,
    content: str,
    content_type: str = "text/markdown",
    sha256: str = "",
    status: str = "current",
) -> None:
    """Garante a sessão e grava/atualiza um artefato no PostgreSQL."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO sessions (session_id)
                VALUES (%s)
                ON CONFLICT (session_id) DO UPDATE SET updated_at = NOW()
                """,
                (session_id,),
            )
            cur.execute(
                """
                INSERT INTO session_artifacts (
                    session_id, artifact_key, content, content_type, sha256, status, updated_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, NOW())
                ON CONFLICT (session_id, artifact_key) DO UPDATE SET
                    content = EXCLUDED.content,
                    content_type = EXCLUDED.content_type,
                    sha256 = EXCLUDED.sha256,
                    status = EXCLUDED.status,
                    updated_at = NOW()
                """,
                (session_id, artifact_key, content, content_type, sha256, status),
            )
        conn.commit()


def get_artifact(session_id: str, artifact_key: str) -> dict[str, Any] | None:
    """Lê um artefato específico da sessão no PostgreSQL."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT session_id, artifact_key, content, content_type, sha256, status, updated_at
                FROM session_artifacts
                WHERE session_id = %s AND artifact_key = %s
                """,
                (session_id, artifact_key),
            )
            return cur.fetchone()


def delete_artifact(session_id: str, artifact_key: str) -> bool:
    """Remove um artefato da sessão no PostgreSQL."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM session_artifacts WHERE session_id = %s AND artifact_key = %s",
                (session_id, artifact_key),
            )
            deleted = cur.rowcount > 0
        conn.commit()
        return deleted


def list_artifacts(session_id: str) -> list[dict[str, Any]]:
    """Lista os metadados de todos os artefatos de uma sessão."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT session_id, artifact_key, content_type, sha256, status, updated_at
                FROM session_artifacts
                WHERE session_id = %s
                ORDER BY artifact_key
                """,
                (session_id,),
            )
            return list(cur.fetchall())
