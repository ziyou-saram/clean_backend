# src/presentation/api/articles.py

import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_db
from src.domain.entities import Article, ArticleCreate, Tag, TagBase, TagCreate, ArticleUpdate
from src.infrastructure.repositories import PostgresArticleRepository
from src.presentation.deps import get_current_user
from src.domain.entities import User, UserRole
from src.presentation.deps import RoleChecker
from src.domain.entities import PaginatedResponse
from src.domain.entities import ArticleStatus
from slugify import slugify 
import uuid
from src.domain.entities import ArticleType
from src.presentation.deps import get_current_user_optional

router = APIRouter()

@router.get("/admin/all", response_model=PaginatedResponse[Article])
async def get_admin_articles(
    page: int = 1,
    limit: int = 20,
    search: Optional[str] = None,
    status: Optional[str] = None, # Админ может фильтровать, а может и нет
    db: AsyncSession = Depends(get_db),
    user: User = Depends(RoleChecker([UserRole.ADMIN])) # 🔒 Защита
):
    repo = PostgresArticleRepository(db)
    # Передаем status=None (или то что выбрал админ), чтобы получить ВСЕ статьи
    return await repo.get_articles(
        page=page, 
        limit=limit, 
        search_query=search,
        status=status 
    )

@router.post("/tags", response_model=Tag)
async def create_tag(data: TagCreate, db: AsyncSession = Depends(get_db)): # <--- Используем TagCreate
    repo = PostgresArticleRepository(db)
    # Обрабатываем возможную ошибку дубликата
    try:
        return await repo.create_tag(data.name, data.slug)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/tags", response_model=List[Tag])
async def get_tags(db: AsyncSession = Depends(get_db)):
    repo = PostgresArticleRepository(db)
    return await repo.get_all_tags()

@router.post("", response_model=Article)  # Пустая строка = /api/v1/articles
async def create_article(
    data: ArticleCreate, 
    current_user: User = Depends(RoleChecker([UserRole.ADMIN, UserRole.AUTHOR])),
    db: AsyncSession = Depends(get_db)
):
    repo = PostgresArticleRepository(db)
    # Просто передаем задачу в репозиторий
    return await repo.create_article(data, current_user.id)

@router.get("/", response_model=PaginatedResponse[Article])
async def get_articles(
    page: int = 1, 
    size: int = 10, 
    tag: str | None = None, # 👈 Фильтр по слагу тега (например, ?tag=it)
    status: ArticleStatus | None = ArticleStatus.PUBLISHED,
    search: str | None = None,
    type: ArticleType | None = None,
    db: AsyncSession = Depends(get_db)
):
    repo = PostgresArticleRepository(db)
    status_value = status.value if status else None
    type_value = type.value if type else None
    return await repo.get_articles(page=page, limit=size, tag_slug=tag, status=status_value, search_query=search, type=type_value)

@router.get("/{slug}", response_model=Article)
async def get_article(
    slug: str, 
    # 👇 1. Добавляем зависимость (пытаемся узнать юзера)
    current_user: User | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db)
):
    print(f"DEBUG: User checking article {slug}. Found user: {current_user}")
    repo = PostgresArticleRepository(db)
    
    # 👇 2. Определяем ID (или None, если гость)
    user_id = current_user.id if current_user else None
    
    # 👇 3. Передаем ID в репозиторий, чтобы он проверил лайк
    article = await repo.get_article_by_slug(slug, user_id=user_id)
    
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    return article

@router.post("/{article_id}/like")
async def like_article(
    article_id: uuid.UUID,
    current_user: User = Depends(get_current_user), # Любой авторизованный
    db: AsyncSession = Depends(get_db)
):
    repo = PostgresArticleRepository(db)
    
    # Сначала проверим, существует ли статья
    article = await repo.get_article_by_id(article_id)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
        
    return await repo.toggle_like(article_id, current_user.id)

@router.patch("/{article_id}", response_model=Article)
async def update_article(
    article_id: uuid.UUID,
    data: ArticleUpdate,
    # Доступ только для авторов и админов
    current_user: User = Depends(RoleChecker([UserRole.ADMIN, UserRole.AUTHOR])),
    db: AsyncSession = Depends(get_db)
):
    repo = PostgresArticleRepository(db)
    
    # 1. Получаем статью, чтобы проверить владельца
    # Нам нужен метод get_by_id, но у нас пока есть только get_by_slug.
    # Давай временно найдем "хаком" через slug или добавим get_by_id в репозиторий.
    # ЛУЧШЕ: Добавь метод get_article_by_id в репозиторий (см. ниже).
    article = await repo.get_article_by_id(article_id) 
    
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")

    # 2. ПРОВЕРКА ПРАВ: Если ты не Админ И это не твоя статья -> Вон отсюда
    if current_user.role != UserRole.ADMIN and article.author_id != current_user.id:
         raise HTTPException(status_code=403, detail="Not enough privileges to edit this article")

    return await repo.update_article(article_id, data)

@router.delete("/{article_id}")
async def delete_article(
    article_id: uuid.UUID,
    current_user: User = Depends(RoleChecker([UserRole.ADMIN, UserRole.AUTHOR])),
    db: AsyncSession = Depends(get_db)
):
    repo = PostgresArticleRepository(db)
    article = await repo.get_article_by_id(article_id)
    
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")

    # ПРОВЕРКА ПРАВ
    if current_user.role != UserRole.ADMIN and article.author_id != current_user.id:
         raise HTTPException(status_code=403, detail="You can delete only your own articles")

    await repo.delete_article(article_id)
    return {"message": "Article deleted successfully"}