"""
Router de perfil — endpoints REST para leitura do perfil do usuário.
Usado pelo frontend para exibir o painel de stats do personagem.
"""

from fastapi import APIRouter, Depends, Response

from session import SessionPaths, get_session_paths, read_text_async

router = APIRouter()


def _parse_md_to_dict(content: str) -> dict[str, str]:
    """Converte arquivo markdown de chave: valor em dicionário."""
    result: dict[str, str] = {}
    for line in content.splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            result[key.strip()] = value.strip()
    return result


@router.get("/")
async def get_profile(response: Response, paths: SessionPaths = Depends(get_session_paths)):
    """Retorna o perfil do usuário como JSON."""
    response.headers["Cache-Control"] = "no-store"
    content = await read_text_async(paths.PROFILE_FILE, "")
    if not content:
        return {"exists": False, "data": {}}

    data = _parse_md_to_dict(content)
    return {"exists": True, "data": data}


@router.get("/quiz-status")
async def get_quiz_status(paths: SessionPaths = Depends(get_session_paths)):
    """Retorna se o quiz foi completado."""
    content = await read_text_async(paths.QUIZ_FILE, "")
    if not content:
        return {"exists": False, "completed": False}
    data = _parse_md_to_dict(content)
    return {
        "exists": True,
        "completed": data.get("Concluído", "false").lower() == "true",
    }
