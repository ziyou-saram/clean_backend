# src/presentation/deps.py

from fastapi import Depends, HTTPException, status, Security
from fastapi.security import APIKeyHeader # 👈 Главное изменение
from jose import jwt, JWTError
from sqlalchemy.ext.asyncio import AsyncSession
import uuid

from src.core.config import settings
from src.core.database import get_db
from src.domain.entities import User, UserRole
from src.infrastructure.repositories import PostgresUserRepository

# 👇 Создаем поле "Authorize" типа API Key (просто строка)
# name="Authorization" означает, что Swagger будет слать заголовок: Authorization: <твоя строка>
api_key_header = APIKeyHeader(name="Authorization", auto_error=False)

async def get_current_user(
    token_header: str | None = Security(api_key_header),
    db: AsyncSession = Depends(get_db)
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    if not token_header:
        raise credentials_exception

    if token_header.startswith("Bearer "):
        token = token_header.split(" ")[1]
    else:
        token = token_header

    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id_str: str = payload.get("sub")
        if user_id_str is None:
            raise credentials_exception
        user_id = uuid.UUID(user_id_str)
    except (JWTError, ValueError):
        raise credentials_exception

    repo = PostgresUserRepository(db)
    user = await repo.get_by_id(user_id)
    
    if user is None:
        raise credentials_exception
        
    return user

# 👇 НОВАЯ ФУНКЦИЯ: Опциональный юзер
async def get_current_user_optional(
    token_header: str | None = Security(api_key_header),
    db: AsyncSession = Depends(get_db)
) -> User | None:
    """
    Возвращает User, если токен валиден.
    Возвращает None, если токена нет ИЛИ он невалиден (истек, подделан).
    Никогда не кидает 401 ошибку.
    """
    if not token_header:
        return None

    if token_header.startswith("Bearer "):
        token = token_header.split(" ")[1]
    else:
        token = token_header

    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id_str: str = payload.get("sub")
        if user_id_str is None:
            return None
        user_id = uuid.UUID(user_id_str)
    except (JWTError, ValueError):
        # Если токен плохой — мы просто считаем пользователя гостем
        return None

    repo = PostgresUserRepository(db)
    user = await repo.get_by_id(user_id)
    
    return user # Может вернуть None, если юзера удалили из базы

# Проверка ролей
class RoleChecker:
    def __init__(self, allowed_roles: list[UserRole]):
        self.allowed_roles = allowed_roles

    def __call__(self, user: User = Depends(get_current_user)) -> User:
        if user.role not in self.allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough privileges"
            )
        return user