"""Testes unitários da camada PostgreSQL (`backend/db.py`)."""

from contextlib import contextmanager
from unittest.mock import MagicMock

import pytest

import config
import db


@pytest.fixture(autouse=True)
def _reset_pool():
    """Garante que o pool global não vaze entre testes."""
    db._pool = None
    yield
    db._pool = None


def _make_mock_pool(fetchone_return=None, fetchall_return=None, rowcount=1):
    cursor = MagicMock()
    cursor.fetchone.return_value = fetchone_return
    cursor.fetchall.return_value = fetchall_return or []
    cursor.rowcount = rowcount

    conn = MagicMock()
    conn.cursor.return_value.__enter__.return_value = cursor
    conn.cursor.return_value.__exit__.return_value = False

    pool = MagicMock()

    @contextmanager
    def _connection():
        yield conn

    pool.connection.side_effect = _connection
    return pool, conn, cursor


def test_schema_sql_contains_expected_tables():
    assert "CREATE TABLE IF NOT EXISTS sessions" in db.SCHEMA_SQL
    assert "CREATE TABLE IF NOT EXISTS session_artifacts" in db.SCHEMA_SQL
    assert "CREATE TABLE IF NOT EXISTS applications" in db.SCHEMA_SQL


def test_init_pool_requires_database_url(monkeypatch):
    monkeypatch.setattr(config, "DATABASE_URL", "")
    with pytest.raises(ValueError, match="DATABASE_URL"):
        db.init_pool()


def test_init_pool_and_close_pool(monkeypatch):
    mock_pool_instance = MagicMock()
    mock_pool_cls = MagicMock(return_value=mock_pool_instance)
    monkeypatch.setattr(db, "ConnectionPool", mock_pool_cls)

    pool = db.init_pool("postgresql://user:pass@localhost:5432/import_vagas")
    assert pool is mock_pool_instance
    assert db.init_pool("postgresql://ignored") is mock_pool_instance
    mock_pool_cls.assert_called_once()

    db.close_pool()
    mock_pool_instance.close.assert_called_once()
    assert db._pool is None


def test_get_connection_raises_when_uninitialized():
    with pytest.raises(RuntimeError, match="não inicializado"):
        with db.get_connection():
            pass


def test_ensure_schema_executes_ddl_and_commits():
    pool, conn, cursor = _make_mock_pool()
    db._pool = pool

    db.ensure_schema()

    cursor.execute.assert_called_once_with(db.SCHEMA_SQL)
    conn.commit.assert_called_once()


def test_db_healthcheck_states():
    assert db.db_healthcheck() == {"status": "uninitialized"}

    pool, _, cursor = _make_mock_pool(fetchone_return={"ok": 1})
    db._pool = pool
    assert db.db_healthcheck() == {"status": "ok"}

    cursor.execute.side_effect = RuntimeError("connection lost")
    assert db.db_healthcheck() == {"status": "error", "detail": "RuntimeError"}


def test_artifact_crud_operations():
    expected_row = {
        "session_id": "sess-1",
        "artifact_key": "profile",
        "content": "# Perfil",
        "content_type": "text/markdown",
        "sha256": "abc123",
        "status": "current",
    }
    pool, conn, cursor = _make_mock_pool(
        fetchone_return=expected_row,
        fetchall_return=[expected_row],
        rowcount=1,
    )
    db._pool = pool

    db.upsert_artifact("sess-1", "profile", "# Perfil", sha256="abc123")
    assert cursor.execute.call_count == 2
    conn.commit.assert_called_once()

    fetched = db.get_artifact("sess-1", "profile")
    assert fetched == expected_row

    listed = db.list_artifacts("sess-1")
    assert listed == [expected_row]

    deleted = db.delete_artifact("sess-1", "profile")
    assert deleted is True
