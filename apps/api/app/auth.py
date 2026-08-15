from __future__ import annotations

import hashlib
import hmac
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, Response, status
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.config import Settings

COOKIE_NAME = "na_real_editor"
MAX_ATTEMPTS = 5
WINDOW_SECONDS = 60
attempts: dict[str, deque[float]] = defaultdict(deque)


def password_matches(provided: str, expected: str) -> bool:
    provided_hash = hashlib.sha256(provided.encode()).digest()
    expected_hash = hashlib.sha256(expected.encode()).digest()
    return hmac.compare_digest(provided_hash, expected_hash)


def enforce_login_rate_limit(client_key: str) -> None:
    now = time.monotonic()
    queue = attempts[client_key]
    while queue and queue[0] < now - WINDOW_SECONDS:
        queue.popleft()
    if len(queue) >= MAX_ATTEMPTS:
        raise HTTPException(status_code=429, detail="Muitas tentativas. Aguarde um minuto.")
    queue.append(now)


def serializer(settings: Settings) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(settings.session_secret, salt="na-real-editor")


def set_session(response: Response, settings: Settings, editor: str = "editor") -> None:
    token = serializer(settings).dumps({"editor": editor})
    response.set_cookie(
        COOKIE_NAME,
        token,
        httponly=True,
        samesite="strict",
        secure=settings.app_env == "production",
        max_age=8 * 60 * 60,
        path="/",
    )


def clear_session(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, path="/")


def require_editor(request: Request, settings: Settings) -> str:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Login necessário")
    try:
        payload = serializer(settings).loads(token, max_age=8 * 60 * 60)
    except (BadSignature, SignatureExpired) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sessão inválida",
        ) from exc
    editor = payload.get("editor") if isinstance(payload, dict) else None
    if not isinstance(editor, str):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sessão inválida")
    return editor
