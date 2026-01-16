# src/presentation/api/comments.py

import uuid
from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.domain.entities import Comment, CommentCreate, User
from src.presentation.deps import get_current_user
# 👇 1. Импортируем правильный репозиторий
from src.infrastructure.repositories import PostgresArticleRepository

router = APIRouter()

@router.get("/{article_id}", response_model=List[Comment])
async def get_comments(
    article_id: uuid.UUID, 
    db: AsyncSession = Depends(get_db)
):
    # 👇 2. Используем PostgresArticleRepository
    repo = PostgresArticleRepository(db)
    # 👇 3. Вызываем новый метод, который возвращает Pydantic модели
    return await repo.get_comments_by_article(article_id)

@router.post("", response_model=Comment)
async def create_comment(
    data: CommentCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    repo = PostgresArticleRepository(db)
    # 👇 4. Передаем объект data целиком и ID юзера
    return await repo.create_comment(data, current_user.id)