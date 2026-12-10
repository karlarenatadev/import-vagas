"""Router de autenticação: registro, login e identidade atual."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field

import auth
import config


router = APIRouter()


class AuthCredentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


def _current_user_dep(request: Request) -> auth.UserContext:
    return auth.resolve_user_from_request(request)


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(body: AuthCredentials) -> dict[str, Any]:
    """Registra um novo usuário e retorna token Bearer."""
    user = await asyncio.to_thread(auth.register_user, body.email, body.password)
    token = auth.create_access_token(user["id"], user["email"])
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": user,
    }


@router.post("/login")
async def login(body: AuthCredentials) -> dict[str, Any]:
    """Autentica um usuário existente e retorna token Bearer."""
    user = await asyncio.to_thread(auth.authenticate_user, body.email, body.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciais invalidas.",
        )
    token = auth.create_access_token(user["id"], user["email"])
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": user,
    }


@router.get("/me")
async def me(user: auth.UserContext = Depends(_current_user_dep)) -> dict[str, Any]:
    """Retorna a identidade efetiva da requisição atual."""
    return {
        "user_id": user.user_id,
        "email": user.email,
        "is_authenticated": user.is_authenticated,
        "app_mode": config.APP_MODE,
    }
