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
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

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
    titulo TEXT NOT NULL,
    empresa TEXT NOT NULL DEFAULT '',
    localizacao TEXT NOT NULL DEFAULT '',
    link TEXT NOT NULL DEFAULT '',
    salario TEXT,
    habilidades_correspondentes TEXT,
    habilidades_faltantes TEXT,
    contagem_correspondencia TEXT,
    status TEXT NOT NULL DEFAULT 'salva',
    notas TEXT,
    data_salva TEXT NOT NULL,
    data_aplicacao TEXT,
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


def _ensure_session_row(cur: Any, session_id: str) -> None:
    cur.execute(
        """
        INSERT INTO sessions (session_id)
        VALUES (%s)
        ON CONFLICT (session_id) DO UPDATE SET updated_at = NOW()
        """,
        (session_id,),
    )


def list_applications_db(session_id: str) -> list[dict[str, Any]]:
    """Lista candidaturas de uma sessão ordenadas por data_salva decrescente."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, data_salva, data_aplicacao, titulo, empresa, localizacao,
                       link, salario, habilidades_correspondentes, habilidades_faltantes,
                       contagem_correspondencia, status, notas
                FROM applications
                WHERE session_id = %s
                ORDER BY data_salva DESC
                """,
                (session_id,),
            )
            return [dict(row) for row in cur.fetchall()]


def create_application_db(session_id: str, app_data: dict[str, Any]) -> dict[str, Any]:
    """Insere uma nova candidatura para a sessão e retorna o registro criado."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            _ensure_session_row(cur, session_id)
            cur.execute(
                """
                INSERT INTO applications (
                    id, session_id, titulo, empresa, localizacao, link, salario,
                    habilidades_correspondentes, habilidades_faltantes,
                    contagem_correspondencia, status, notas, data_salva, data_aplicacao
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id, data_salva, data_aplicacao, titulo, empresa, localizacao,
                          link, salario, habilidades_correspondentes, habilidades_faltantes,
                          contagem_correspondencia, status, notas
                """,
                (
                    app_data["id"],
                    session_id,
                    app_data["titulo"],
                    app_data["empresa"],
                    app_data["localizacao"],
                    app_data.get("link", ""),
                    app_data.get("salario"),
                    app_data.get("habilidades_correspondentes"),
                    app_data.get("habilidades_faltantes"),
                    app_data.get("contagem_correspondencia"),
                    app_data.get("status", "salva"),
                    app_data.get("notas"),
                    app_data["data_salva"],
                    app_data.get("data_aplicacao"),
                ),
            )
            row = cur.fetchone()
        conn.commit()
    return dict(row) if row is not None else dict(app_data)


def update_application_db(
    session_id: str,
    app_id: str,
    *,
    status: str | None = None,
    notas: str | None = None,
    data_aplicacao: str | None = None,
    auto_application_date: str | None = None,
) -> dict[str, Any] | None:
    """Atualiza campos permitidos de uma candidatura existente."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, data_salva, data_aplicacao, titulo, empresa, localizacao,
                       link, salario, habilidades_correspondentes, habilidades_faltantes,
                       contagem_correspondencia, status, notas
                FROM applications
                WHERE session_id = %s AND id = %s
                """,
                (session_id, app_id),
            )
            existing = cur.fetchone()
            if existing is None:
                return None

            new_status = status if status is not None else existing["status"]
            new_notas = notas if notas is not None else existing["notas"]
            new_data_aplicacao = existing["data_aplicacao"]
            if status == "aplicada" and not new_data_aplicacao and auto_application_date:
                new_data_aplicacao = auto_application_date
            if data_aplicacao is not None:
                new_data_aplicacao = data_aplicacao

            cur.execute(
                """
                UPDATE applications
                SET status = %s,
                    notas = %s,
                    data_aplicacao = %s,
                    updated_at = NOW()
                WHERE session_id = %s AND id = %s
                RETURNING id, data_salva, data_aplicacao, titulo, empresa, localizacao,
                          link, salario, habilidades_correspondentes, habilidades_faltantes,
                          contagem_correspondencia, status, notas
                """,
                (new_status, new_notas, new_data_aplicacao, session_id, app_id),
            )
            updated = cur.fetchone()
        conn.commit()
    return dict(updated) if updated is not None else None


def delete_application_db(session_id: str, app_id: str) -> bool:
    """Remove uma candidatura da sessão no PostgreSQL."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM applications WHERE session_id = %s AND id = %s",
                (session_id, app_id),
            )
            deleted = cur.rowcount > 0
        conn.commit()
    return deleted


def get_application_stats_db(session_id: str) -> dict[str, Any]:
    """Retorna total e contagem por status das candidaturas da sessão."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT status, COUNT(*) AS total
                FROM applications
                WHERE session_id = %s
                GROUP BY status
                """,
                (session_id,),
            )
            rows = cur.fetchall()
    by_status = {str(row["status"] or "salva"): int(row["total"]) for row in rows}
    return {"total": sum(by_status.values()), "by_status": by_status}


def create_user_db(user_id: str, email: str, password_hash: str) -> dict[str, Any]:
    """Cria um usuário na tabela users e retorna seus metadados."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO users (id, email, password_hash)
                VALUES (%s, %s, %s)
                RETURNING id, email, created_at
                """,
                (user_id, email.lower().strip(), password_hash),
            )
            row = cur.fetchone()
        conn.commit()
    return dict(row) if row is not None else {"id": user_id, "email": email.lower().strip()}


def get_user_by_email_db(email: str) -> dict[str, Any] | None:
    """Busca usuário por e-mail normalizado."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, email, password_hash, created_at FROM users WHERE email = %s",
                (email.lower().strip(),),
            )
            row = cur.fetchone()
    return dict(row) if row is not None else None
