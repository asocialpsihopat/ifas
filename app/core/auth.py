"""
JWT-аутентификация для админ-панели.

Обеспечивает создание и проверку JWT-токенов для доступа к /api/admin/*.
Секретный ключ выводится из ADMIN_PASSWORD, чтобы не требовать
дополнительных переменных окружения.
"""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWTError

from app.core.config import get_settings

JWT_ALGORITHM = "HS256"
JWT_EXPIRY_HOURS = 24

security_scheme = HTTPBearer(auto_error=False)


def _get_jwt_secret() -> str:
    """Возвращает JWT-секрет.

    Приоритет:
    1. JWT_SECRET из переменной окружения (рекомендуется)
    2. SHA-256 хеш от admin_password + соль (deprecated)
    """
    settings = get_settings()
    if settings.jwt_secret:
        return settings.jwt_secret
    seed = settings.admin_password + "ifas-jwt-salt"
    return hashlib.sha256(seed.encode()).hexdigest()


def create_admin_token() -> str:
    """Создаёт JWT-токен для администратора.

    В будущем здесь можно добавить payload с ролью/id пользователя
    для поддержки OAuth2 и разных уровней доступа.

    Returns:
        JWT-токен в виде строки.
    """
    secret = _get_jwt_secret()
    payload = {
        "sub": "admin",
        "role": "admin",
        "iat": datetime.now(UTC),
        "exp": datetime.now(UTC) + timedelta(hours=JWT_EXPIRY_HOURS),
    }
    return jwt.encode(payload, secret, algorithm=JWT_ALGORITHM)


async def verify_admin_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(security_scheme),
) -> str:
    """FastAPI-зависимость для проверки JWT-токена.

    Используется как Depends в маршрутах /api/admin/*.

    Args:
        credentials: HTTP Bearer-токен из заголовка Authorization.

    Returns:
        role пользователя (сейчас всегда "admin").

    Raises:
        HTTPException 401: если токен отсутствует, просрочен или невалиден.
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Требуется авторизация",
            headers={"WWW-Authenticate": "Bearer"},
        )

    secret = _get_jwt_secret()
    try:
        payload = jwt.decode(credentials.credentials, secret, algorithms=[JWT_ALGORITHM])
        role: str = payload.get("role", "admin")  # pyjwt.decode() возвращает Any, аннотируем явно
        return role
    except PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Невалидный или просроченный токен",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None
