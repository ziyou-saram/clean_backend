# src/presentation/api/users.py

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List

from src.core.database import get_db
from src.domain.entities import User, UserUpdate
from src.presentation.deps import get_current_user
from src.infrastructure.repositories import PostgresUserRepository
from src.presentation.deps import RoleChecker, UserRole
from pydantic import BaseModel
import uuid

router = APIRouter()

class UserRoleUpdate(BaseModel):
    role: UserRole

@router.get("/me", response_model=User)
async def read_users_me(current_user: User = Depends(get_current_user)):
    """
    Получить МОЙ профиль.
    Не нужно ходить в базу, так как get_current_user уже всё достал.
    """
    return current_user

@router.patch("/me", response_model=User)
async def update_user_me(
    data: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Обновить МОЙ профиль (имя, аватарку, био).
    """
    repo = PostgresUserRepository(db)
    # Мы обновляем именно current_user.id, чтобы нельзя было менять чужие профили
    return await repo.update_user(current_user.id, data)

@router.get("/", response_model=list[User])
async def get_all_users(
    limit: int = 50,
    offset: int = 0,
    # 🔒 ТОЛЬКО АДМИН
    current_user: User = Depends(RoleChecker([UserRole.ADMIN])),
    db: AsyncSession = Depends(get_db)
):
    repo = PostgresUserRepository(db)
    return await repo.get_all_users(limit, offset)

@router.patch("/{user_id}/role", response_model=User)
async def change_user_role(
    user_id: uuid.UUID,
    data: UserRoleUpdate,
    # 🔒 ТОЛЬКО АДМИН
    current_user: User = Depends(RoleChecker([UserRole.ADMIN])),
    db: AsyncSession = Depends(get_db)
):
    repo = PostgresUserRepository(db)
    updated = await repo.update_user_role(user_id, data.role.value)
    if not updated:
        raise HTTPException(status_code=404, detail="User not found")
    return updated

# 👇 1. Получить список всех пользователей (ADMIN ONLY)
@router.get("", response_model=List[User], dependencies=[Depends(RoleChecker([UserRole.ADMIN]))])
async def get_all_users(
    skip: int = 0,
    limit: int = 50,
    db: AsyncSession = Depends(get_db)
):
    repo = PostgresUserRepository(db)
    return await repo.get_all_users(limit=limit, offset=skip)

# 👇 2. Изменить любого пользователя (ADMIN ONLY)
# Этот метод позволяет менять роль и статус (бан/разбан)
@router.patch("/{user_id}", response_model=User, dependencies=[Depends(RoleChecker([UserRole.ADMIN]))])
async def update_user_by_admin(
    user_id: uuid.UUID,
    data: UserUpdate, # Используем ту же схему, там есть role и is_active?
    db: AsyncSession = Depends(get_db)
):
    repo = PostgresUserRepository(db)
    
    # 1. Проверяем, существует ли юзер
    existing_user = await repo.get_by_id(user_id)
    if not existing_user:
        raise HTTPException(status_code=404, detail="User not found")

    # 2. Обновляем (repo.update_user у тебя уже есть и он универсальный)
    # Но нам нужно убедиться, что UserUpdate позволяет передавать is_active и role.
    # Если в Pydantic модели UserUpdate этих полей нет — добавь их!
    return await repo.update_user(user_id, data)