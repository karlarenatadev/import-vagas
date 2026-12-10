"""Testes unitários da camada PostgreSQL (`backend/db.py`)."""

import asyncio
import json
from contextlib import contextmanager
from unittest.mock import MagicMock

import pytest

import artifacts
import config
import db
import session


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


def test_applications_db_crud_and_stats():
    app_row = {
        "id": "app-1",
        "data_salva": "2026-12-10T16:00:00",
        "data_aplicacao": None,
        "titulo": "Backend Python",
        "empresa": "Acme",
        "localizacao": "Remoto",
        "link": "https://example.com/vaga",
        "salario": None,
        "habilidades_correspondentes": "Python, SQL",
        "habilidades_faltantes": None,
        "contagem_correspondencia": "2/2",
        "status": "salva",
        "notas": None,
    }
    pool, conn, cursor = _make_mock_pool(
        fetchone_return=app_row,
        fetchall_return=[app_row],
        rowcount=1,
    )
    db._pool = pool

    created = db.create_application_db("sess-1", app_row)
    assert created["id"] == "app-1"
    assert conn.commit.call_count == 1

    listed = db.list_applications_db("sess-1")
    assert listed == [app_row]

    updated = db.update_application_db(
        "sess-1",
        "app-1",
        status="aplicada",
        auto_application_date="2026-12-10T16:30:00",
    )
    assert updated is not None

    deleted = db.delete_application_db("sess-1", "app-1")
    assert deleted is True

    cursor.fetchall.return_value = [{"status": "salva", "total": 2}]
    stats = db.get_application_stats_db("sess-1")
    assert stats == {"total": 2, "by_status": {"salva": 2}}


def test_session_write_through_and_read_fallback_postgres(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "STORAGE_BACKEND", "postgres")
    calls = []

    def fake_upsert(**kwargs):
        calls.append(kwargs)

    monkeypatch.setattr(db, "upsert_artifact", fake_upsert)
    monkeypatch.setattr(
        db,
        "get_artifact",
        lambda session_id, artifact_key: {"content": "# Do Banco"}
        if (session_id, artifact_key) == ("sess-pg", "user-profile.md")
        else None,
    )

    paths = session.SessionPaths("sess-pg", base_dir=tmp_path)
    session.write_text_atomic(paths.PROFILE_FILE, "# Perfil Local")
    assert len(calls) == 1
    assert calls[0]["session_id"] == "sess-pg"
    assert calls[0]["artifact_key"] == "user-profile.md"

    # Remove arquivo local para validar fallback de leitura no PostgreSQL
    paths.PROFILE_FILE.unlink()
    content = asyncio.run(session.read_text_async(paths.PROFILE_FILE))
    assert content == "# Do Banco"


def test_artifacts_load_manifest_falls_back_to_postgres(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "STORAGE_BACKEND", "postgres")
    manifest_payload = json.dumps(
        {
            "schema_version": 1,
            "artifacts": {},
        }
    )
    monkeypatch.setattr(
        db,
        "get_artifact",
        lambda session_id, artifact_key: {"content": manifest_payload}
        if artifact_key == artifacts.MANIFEST_FILENAME
        else None,
    )

    session_dir = tmp_path / "sessions" / "sess-pg"
    manifest = artifacts.load_manifest(session_dir)
    assert manifest.legacy is False
    assert manifest.schema_version == 1
