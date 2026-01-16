# src/presentation/api/admin.py

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from src.core.database import get_db
from src.domain.entities import User, UserRole
from src.presentation.deps import RoleChecker, get_current_user
from src.infrastructure.models import ArticleModel, UserModel, CommentModel

router = APIRouter()

# Только для админов!
@router.get("/stats")
async def get_admin_stats(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(RoleChecker([UserRole.ADMIN]))
):
    # Считаем количество записей в таблицах
    # (Это простейший способ, для high-load лучше кэшировать, но нам пока ок)
    
    articles_count = await db.scalar(select(func.count()).select_from(ArticleModel))
    users_count = await db.scalar(select(func.count()).select_from(UserModel))
    comments_count = await db.scalar(select(func.count()).select_from(CommentModel))
    
    # Можно еще посчитать просмотры
    total_views = await db.scalar(select(func.sum(ArticleModel.views))) or 0

    return {
        "articles": articles_count,
        "users": users_count,
        "comments": comments_count,
        "views": total_views
    }