# src/domain/entities.py

import uuid
from enum import Enum
from typing import List
from pydantic import BaseModel, ConfigDict, EmailStr
from datetime import datetime
from typing import Generic, TypeVar

class UserRole(str, Enum):
    USER = "user"
    ADMIN = "admin"
    AUTHOR = "author"

class UserUpdate(BaseModel):
    full_name: str | None = None
    avatar_url: str | None = None
    bio: str | None = None
    # 👇 Добавь эти поля, чтобы админ мог их менять
    role: UserRole | None = None
    is_active: bool | None = None

class ArticleType(str, Enum):
    NEWS = "news"
    ARTICLE = "article"

class ArticleStatus(str, Enum):
    DRAFT = "draft"
    PUBLISHED = "published"

# --- TAGS ---
class TagCreate(BaseModel):
    name: str
    slug: str | None = None
    
class TagBase(BaseModel):
    name: str
    slug: str

class Tag(TagBase):
    id: uuid.UUID
    model_config = ConfigDict(from_attributes=True)

# --- USERS ---
class User(BaseModel):
    id: uuid.UUID
    email: EmailStr
    full_name: str | None = None
    role: UserRole = UserRole.USER
    is_active: bool = True
    created_at: datetime | None = None
    avatar_url: str | None = None
    bio: str | None = None

    model_config = ConfigDict(from_attributes=True)

# --- ARTICLES ---
class ArticleBase(BaseModel):
    title: str
    content: str
    type: ArticleType = ArticleType.ARTICLE
    cover_image: str | None = None
    status: ArticleStatus = ArticleStatus.DRAFT

class ArticleCreate(ArticleBase):
    tags: List[str] = []

class ArticleUpdate(BaseModel):
    title: str | None = None
    content: str | None = None
    cover_image: str | None = None
    status: ArticleStatus | None = None
    tags: List[str] | None = None

class Article(ArticleBase):
    id: uuid.UUID
    slug: str
    views: int = 0
    created_at: datetime | None = None
    author_id: uuid.UUID
    tags: List[Tag] = []
    likes: int = 0
    is_liked: bool = False
    
    model_config = ConfigDict(from_attributes=True)

class CommentBase(BaseModel):
    content: str
    article_id: uuid.UUID
    parent_id: uuid.UUID | None = None

# Для создания (все поля обязательны, кроме parent_id)
class CommentCreate(CommentBase):
    pass

# 👇 Для ответа (РЕКУРСИВНАЯ СХЕМА)
class Comment(CommentBase):
    id: uuid.UUID
    author_id: uuid.UUID
    created_at: datetime
    
    # 🔥 ВАЖНО: Возвращаем полный объект автора, а не просто email
    author: User 
    
    # Рекурсия (список дочерних комментариев)
    children: List["Comment"] = []

    model_config = ConfigDict(from_attributes=True)

# Pydantic магия для рекурсии
Comment.model_rebuild()

T = TypeVar("T")

class PaginatedResponse(BaseModel, Generic[T]):
    items: List[T]
    total: int
    page: int
    size: int
    pages: int