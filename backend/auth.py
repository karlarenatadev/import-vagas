"""
Autenticação, UserContext, validação de Origin e rate limiting.

Suporta dois modos de execução via ``config.APP_MODE``:
- ``local``: permite sessão anônima via ``X-Session-Id`` para desenvolvimento.
- ``public``: exige token Bearer válido em REST e WebSocket, valida Origin
  e vincula a sessão estritamente ao ``user_id`` autenticado.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Any

from fastapi import HTTPException, Request, WebSocket, status

import config
import db
from logging_config import get_logger


logger = get_logger(__name__)

# Armazenamento em memória usado apenas quando STORAGE_BACKEND=file (dev/testes)
_local_users: dict[str, dict[str, str]] = {}

# Janela deslizante em memória para rate limiting por identificador
_rate_buckets: dict[str, deque[float]] = defaultdict(deque)


@dataclass(frozen=True)
class UserContext:
    """Identidade efetiva da requisição."""

    user_id: str
    email: str = ""
    is_authenticated: bool = False
    mode: str = "local"


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def hash_password(password: str) -> str:
    """Gera hash scrypt com salt aleatório."""
    salt = secrets.token_hex(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt.encode("utf-8"),
        n=16384,
        r=8,
        p=1,
    )
    return f"scrypt${salt}${derived.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verifica senha contra hash scrypt em tempo constante."""
    try:
        algo, salt, expected_hex = stored_hash.split("$", 2)
        if algo != "scrypt":
            return False
        derived = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt.encode("utf-8"),
            n=16384,
            r=8,
            p=1,
        )
        return hmac.compare_digest(derived.hex(), expected_hex)
    except (ValueError, TypeError):
        return False


def create_access_token(
    user_id: str,
    email: str = "",
    ttl_seconds: int | None = None,
) -> str:
    """Assina um token JWT HS256 compacto com validade configurável."""
    now = int(time.time())
    ttl = ttl_seconds if ttl_seconds is not None else config.AUTH_TOKEN_TTL_SECONDS
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": user_id,
        "email": email,
        "iat": now,
        "exp": now + ttl,
    }
    header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    sig = hmac.new(config.AUTH_SECRET.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header_b64}.{payload_b64}.{_b64url_encode(sig)}"


def verify_access_token(token: str) -> dict[str, Any] | None:
    """Valida assinatura e expiração de um token JWT HS256."""
    try:
        parts = token.strip().split(".")
        if len(parts) != 3:
            return None
        header_b64, payload_b64, sig_b64 = parts
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        expected_sig = hmac.new(
            config.AUTH_SECRET.encode("utf-8"),
            signing_input,
            hashlib.sha256,
        ).digest()
        provided_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, provided_sig):
            return None
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if not isinstance(payload, dict) or not payload.get("sub"):
            return None
        exp = payload.get("exp")
        if not isinstance(exp, (int, float)) or exp < time.time():
            return None
        return payload
    except (ValueError, TypeError, json.JSONDecodeError, UnicodeDecodeError):
        return None


def register_user(email: str, password: str) -> dict[str, Any]:
    """Registra usuário no PostgreSQL ou no store em memória (modo file)."""
    normalized = email.lower().strip()
    user_id = secrets.token_hex(12)
    pw_hash = hash_password(password)

    if config.STORAGE_BACKEND == "postgres":
        if db.get_user_by_email_db(normalized) is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="E-mail ja cadastrado.",
            )
        return db.create_user_db(user_id, normalized, pw_hash)

    if normalized in _local_users:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="E-mail ja cadastrado.",
        )
    record = {"id": user_id, "email": normalized, "password_hash": pw_hash}
    _local_users[normalized] = record
    return {"id": user_id, "email": normalized}


def authenticate_user(email: str, password: str) -> dict[str, Any] | None:
    """Autentica usuário por e-mail e senha."""
    normalized = email.lower().strip()
    if config.STORAGE_BACKEND == "postgres":
        user = db.get_user_by_email_db(normalized)
    else:
        user = _local_users.get(normalized)

    if not user or not verify_password(password, str(user.get("password_hash", ""))):
        return None
    return {"id": str(user["id"]), "email": str(user["email"])}


def _extract_bearer_token(auth_header: str | None) -> str | None:
    if not auth_header:
        return None
    scheme, _, token = auth_header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


def resolve_user_from_request(request: Request) -> UserContext:
    """Resolve UserContext a partir do header Authorization e APP_MODE."""
    token = _extract_bearer_token(request.headers.get("authorization"))
    if token:
        payload = verify_access_token(token)
        if payload is not None:
            return UserContext(
                user_id=str(payload["sub"]),
                email=str(payload.get("email", "")),
                is_authenticated=True,
                mode=config.APP_MODE,
            )
        if config.APP_MODE == "public":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token invalido ou expirado.",
                headers={"WWW-Authenticate": "Bearer"},
            )

    if config.APP_MODE == "public":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autenticacao obrigatoria em modo publico.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return UserContext(user_id="local", is_authenticated=False, mode="local")


def is_origin_allowed(origin: str | None) -> bool:
    """Verifica se o header Origin está na allowlist configurada."""
    if not origin:
        return config.APP_MODE != "public"
    if "*" in config.ALLOWED_ORIGINS:
        return True
    return origin.rstrip("/") in {o.rstrip("/") for o in config.ALLOWED_ORIGINS}


def resolve_user_from_websocket(websocket: WebSocket) -> UserContext | None:
    """Valida Origin e token Bearer no handshake do WebSocket."""
    origin = websocket.headers.get("origin")
    if not is_origin_allowed(origin):
        logger.warning(
            "Origin WebSocket rejeitada",
            extra={"event": "ws_origin_rejected", "origin": origin},
        )
        return None

    token = websocket.query_params.get("token") or _extract_bearer_token(
        websocket.headers.get("authorization")
    )
    if token:
        payload = verify_access_token(token)
        if payload is not None:
            return UserContext(
                user_id=str(payload["sub"]),
                email=str(payload.get("email", "")),
                is_authenticated=True,
                mode=config.APP_MODE,
            )
        if config.APP_MODE == "public":
            return None

    if config.APP_MODE == "public":
        return None

    return UserContext(user_id="local", is_authenticated=False, mode="local")


def check_rate_limit(key: str) -> tuple[bool, int]:
    """Aplica rate limit de janela deslizante. Retorna (permitido, retry_after_s)."""
    if not config.RATE_LIMIT_ENABLED:
        return True, 0

    now = time.monotonic()
    window = max(1, config.RATE_LIMIT_WINDOW_SECONDS)
    limit = max(1, config.RATE_LIMIT_REQUESTS)
    bucket = _rate_buckets[key]

    cutoff = now - window
    while bucket and bucket[0] <= cutoff:
        bucket.popleft()

    if len(bucket) >= limit:
        retry_after = max(1, int(window - (now - bucket[0])) + 1)
        return False, retry_after

    bucket.append(now)
    return True, 0
