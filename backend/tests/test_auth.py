"""Testes de autenticação, isolamento por UserContext, WebSocket Origin e rate limiting."""

import asyncio

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

import auth
import config
import db
import main
import session


@pytest.fixture(autouse=True)
def _reset_auth_state(tmp_path, monkeypatch):
    auth._local_users.clear()
    auth._rate_buckets.clear()
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "STORAGE_BACKEND", "file")
    monkeypatch.setattr(config, "APP_MODE", "local")
    monkeypatch.setattr(config, "RATE_LIMIT_ENABLED", False)
    monkeypatch.setattr(config, "AUTH_SECRET", "test-secret-key")
    yield
    auth._local_users.clear()
    auth._rate_buckets.clear()


def test_register_login_and_me_flow():
    client = TestClient(main.app)

    reg = client.post(
        "/api/auth/register",
        json={"email": "alice@example.com", "password": "secret-password"},
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    assert token

    dup = client.post(
        "/api/auth/register",
        json={"email": "alice@example.com", "password": "secret-password"},
    )
    assert dup.status_code == 409

    bad_login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "wrong-password"},
    )
    assert bad_login.status_code == 401

    login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "secret-password"},
    )
    assert login.status_code == 200

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"
    assert me.json()["is_authenticated"] is True


def test_public_mode_blocks_unauthenticated_and_default_session(monkeypatch):
    monkeypatch.setattr(config, "APP_MODE", "public")
    client = TestClient(main.app)

    assert client.get("/api/profile/").status_code == 401
    assert client.get("/api/applications/").status_code == 401
    assert client.get("/api/applications/", headers={"X-Session-Id": "_default"}).status_code == 401
    assert client.get("/api/auth/me").status_code == 401


def test_public_mode_isolates_user_a_from_user_b(monkeypatch):
    monkeypatch.setattr(config, "APP_MODE", "public")
    client = TestClient(main.app)

    res_a = client.post(
        "/api/auth/register",
        json={"email": "usera@example.com", "password": "password-a"},
    )
    res_b = client.post(
        "/api/auth/register",
        json={"email": "userb@example.com", "password": "password-b"},
    )
    token_a = res_a.json()["access_token"]
    token_b = res_b.json()["access_token"]
    user_b_id = res_b.json()["user"]["id"]

    created_b = client.post(
        "/api/applications/",
        headers={"Authorization": f"Bearer {token_b}"},
        json={
            "titulo": "Engenheira Backend",
            "empresa": "Empresa B",
            "localizacao": "Remoto",
        },
    )
    assert created_b.status_code == 200
    app_b_id = created_b.json()["id"]

    # Usuário A tenta ler dados de B forjando X-Session-Id
    list_a = client.get(
        "/api/applications/",
        headers={
            "Authorization": f"Bearer {token_a}",
            "X-Session-Id": f"user-{user_b_id}",
        },
    )
    assert list_a.status_code == 200
    assert list_a.json() == []

    # Usuário A tenta alterar candidatura de B
    patch_a = client.patch(
        f"/api/applications/{app_b_id}",
        headers={
            "Authorization": f"Bearer {token_a}",
            "X-Session-Id": f"user-{user_b_id}",
        },
        json={"status": "aplicada"},
    )
    assert patch_a.status_code == 404


def test_websocket_rejects_unauthenticated_and_bad_origin_in_public_mode(monkeypatch):
    monkeypatch.setattr(config, "APP_MODE", "public")
    client = TestClient(main.app)

    # Sem token e sem Origin
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect("/ws/chat"):
            pass
    assert exc_info.value.code == 1008

    # Com token válido, mas Origin não autorizada
    reg = client.post(
        "/api/auth/register",
        json={"email": "wsuser@example.com", "password": "ws-password"},
    )
    token = reg.json()["access_token"]

    with pytest.raises(WebSocketDisconnect) as exc_origin:
        with client.websocket_connect(
            f"/ws/chat?token={token}",
            headers={"Origin": "https://evil.example.com"},
        ):
            pass
    assert exc_origin.value.code == 1008

    # Com token válido e Origin permitida
    with client.websocket_connect(
        f"/ws/chat?token={token}",
        headers={"Origin": "http://localhost:5173"},
    ) as ws:
        msg = ws.receive_json()
        assert msg["type"] == "state"


def test_rate_limit_middleware_returns_429(monkeypatch):
    monkeypatch.setattr(config, "RATE_LIMIT_ENABLED", True)
    monkeypatch.setattr(config, "RATE_LIMIT_REQUESTS", 2)
    monkeypatch.setattr(config, "RATE_LIMIT_WINDOW_SECONDS", 60)
    client = TestClient(main.app)

    assert client.get("/api/profile/", headers={"X-Session-Id": "rl-sess"}).status_code == 200
    assert client.get("/api/profile/", headers={"X-Session-Id": "rl-sess"}).status_code == 200
    blocked = client.get("/api/profile/", headers={"X-Session-Id": "rl-sess"})
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers


def test_read_text_async_prioritizes_postgres_over_stale_disk(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "STORAGE_BACKEND", "postgres")
    monkeypatch.setattr(
        db,
        "get_artifact",
        lambda session_id, artifact_key: {"content": "# Do Postgres"}
        if (session_id, artifact_key) == ("sess-1", "user-profile.md")
        else None,
    )

    paths = session.SessionPaths("sess-1", base_dir=tmp_path)
    paths.PROFILE_FILE.parent.mkdir(parents=True, exist_ok=True)
    paths.PROFILE_FILE.write_text("# Arquivo Antigo Local", encoding="utf-8")

    content = asyncio.run(session.read_text_async(paths.PROFILE_FILE))
    assert content == "# Do Postgres"
