# src/infrastructure/repositories.py

import uuid
from slugify import slugify
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from sqlalchemy import select, func, update, delete, or_
from sqlalchemy.orm import joinedload, selectinload # 👈 selectinload важен для рекурсии
from src.infrastructure.models import CommentModel

from src.domain.interfaces import IUserRepository
from src.domain.entities import (
    User, Article, ArticleCreate, Tag, PaginatedResponse, 
    CommentCreate, Comment, ArticleUpdate, UserUpdate
)
from src.infrastructure.models import (
    UserModel, ArticleModel, TagModel, ArticleLikeModel, CommentModel
)

class PostgresUserRepository(IUserRepository):
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, user: User, password_hash: str) -> User:
        db_user = UserModel(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=user.role.value,
            hashed_password=password_hash,
            is_active=user.is_active
        )
        self.db.add(db_user)
        await self.db.commit()
        await self.db.refresh(db_user)
        return User.model_validate(db_user)

    async def get_by_email(self, email: str) -> User | None:
        result = await self.db.execute(select(UserModel).where(UserModel.email == email))
        db_user = result.scalars().first()
        return User.model_validate(db_user) if db_user else None
    
    async def get_user_with_hash(self, email: str) -> UserModel | None:
        result = await self.db.execute(select(UserModel).where(UserModel.email == email))
        return result.scalars().first()

    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        result = await self.db.execute(select(UserModel).where(UserModel.id == user_id))
        db_user = result.scalars().first()
        return User.model_validate(db_user) if db_user else None

    async def update_user(self, user_id: uuid.UUID, data: UserUpdate) -> User:
        query = select(UserModel).where(UserModel.id == user_id)
        result = await self.db.execute(query)
        db_user = result.scalars().first()
        
        if not db_user:
            raise ValueError("User not found")
            
        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(db_user, key, value)
            
        await self.db.commit()
        await self.db.refresh(db_user)
        
        return User.model_validate(db_user)

    async def get_all_users(self, limit: int = 50, offset: int = 0) -> list[User]:
        query = select(UserModel).limit(limit).offset(offset).order_by(UserModel.created_at.desc())
        result = await self.db.execute(query)
        return [User.model_validate(u) for u in result.scalars().all()]

    async def update_user_role(self, user_id: uuid.UUID, role: str) -> User | None:
        query = select(UserModel).where(UserModel.id == user_id)
        result = await self.db.execute(query)
        db_user = result.scalars().first()
        
        if db_user:
            db_user.role = role
            await self.db.commit()
            await self.db.refresh(db_user)
            return User.model_validate(db_user)
        return None


class PostgresArticleRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    # --- TAGS ---
    async def create_tag(self, name: str, slug: str | None = None) -> Tag:
        if not slug:
            slug = slugify(name)
        if not slug:
            slug = str(uuid.uuid4())[:8]

        tag = TagModel(id=uuid.uuid4(), name=name, slug=slug)
        try:
            self.db.add(tag)
            await self.db.commit()
            await self.db.refresh(tag)
            return Tag.model_validate(tag)
        except Exception:
            await self.db.rollback()
            raise ValueError(f"Тег '{name}' или слаг '{slug}' уже существует")

    async def get_all_tags(self) -> List[Tag]:
        result = await self.db.execute(select(TagModel))
        return [Tag.model_validate(t) for t in result.scalars().all()]

    # --- ARTICLES ---
    async def create_article(self, data: ArticleCreate, author_id: uuid.UUID) -> Article:
        slug = slugify(data.title)
        if not slug:
            slug = str(uuid.uuid4())

        article_data = data.model_dump(exclude={"tags"}) 
        
        new_article = ArticleModel(
            **article_data,
            author_id=author_id,
            slug=slug
        )
        
        self.db.add(new_article)
        
        if data.tags:
            try:
                stmt = select(TagModel).where(TagModel.slug.in_(data.tags))
                result = await self.db.execute(stmt)
                existing_tags = result.scalars().all()
                new_article.tags.extend(existing_tags)
            except Exception:
                pass 

        await self.db.commit()
        await self.db.refresh(new_article) 
        
        return Article.model_validate(new_article)

    async def get_articles(
        self, 
        page: int = 1, 
        limit: int = 10, 
        tag_slug: str | None = None,
        status: str | None = "published",
        search_query: str | None = None,
        type: str | None = None
    ) -> PaginatedResponse[Article]:
        
        offset = (page - 1) * limit
        
        query = select(ArticleModel)
        count_query = select(func.count()).select_from(ArticleModel)

        if status:
            query = query.where(ArticleModel.status == status)
            count_query = count_query.where(ArticleModel.status == status)
        
        if tag_slug:
            query = query.join(ArticleModel.tags).where(TagModel.slug == tag_slug)
            count_query = count_query.join(ArticleModel.tags).where(TagModel.slug == tag_slug)

        if search_query:
            search_filter = or_(
                ArticleModel.title.ilike(f"%{search_query}%"),
                ArticleModel.content.ilike(f"%{search_query}%")
            )
            query = query.where(search_filter)
            count_query = count_query.where(search_filter)

        if type:
            query = query.where(ArticleModel.type == type)
            count_query = count_query.where(ArticleModel.type == type)
        
        total = await self.db.scalar(count_query) or 0
        
        query = query.order_by(ArticleModel.created_at.desc()).limit(limit).offset(offset)
        result = await self.db.execute(query)
        items = [Article.model_validate(a) for a in result.scalars().all()]
        
        pages = (total + limit - 1) // limit if limit > 0 else 0
        
        return PaginatedResponse(
            items=items,
            total=total,
            page=page,
            size=limit,
            pages=pages
        )

    async def get_article_by_slug(self, slug: str, user_id: uuid.UUID | None = None) -> Article | None:
        stmt = (
            update(ArticleModel)
            .where(ArticleModel.slug == slug)
            .values(views=ArticleModel.views + 1)
            .execution_options(synchronize_session=False)
        )
        await self.db.execute(stmt)
        await self.db.commit()

        query = (
            select(ArticleModel)
            .options(
                selectinload(ArticleModel.tags), 
                joinedload(ArticleModel.author)
            )
            .where(ArticleModel.slug == slug)
        )
        result = await self.db.execute(query)
        db_article = result.scalars().first()
        
        if not db_article:
            return None
            
        article_dto = Article.model_validate(db_article)

        if user_id:
            like_query = select(ArticleLikeModel).where(
                ArticleLikeModel.article_id == db_article.id,
                ArticleLikeModel.user_id == user_id
            )
            like_result = await self.db.execute(like_query)
            
            if like_result.scalars().first():
                article_dto.is_liked = True
            else:
                article_dto.is_liked = False
        
        return article_dto

    async def get_article_by_id(self, article_id: uuid.UUID) -> Article | None:
        query = select(ArticleModel).where(ArticleModel.id == article_id)
        result = await self.db.execute(query)
        db_article = result.scalars().first()
        return Article.model_validate(db_article) if db_article else None

    async def toggle_like(self, article_id: uuid.UUID, user_id: uuid.UUID) -> dict:
        query = select(ArticleLikeModel).where(
            ArticleLikeModel.article_id == article_id,
            ArticleLikeModel.user_id == user_id
        )
        result = await self.db.execute(query)
        existing_like = result.scalars().first()

        if existing_like:
            await self.db.delete(existing_like)
            stmt = (
                update(ArticleModel)
                .where(ArticleModel.id == article_id)
                .values(likes=ArticleModel.likes - 1)
            )
            await self.db.execute(stmt)
            await self.db.commit()
            return {"status": "unliked"}
            
        else:
            new_like = ArticleLikeModel(article_id=article_id, user_id=user_id)
            self.db.add(new_like)
            stmt = (
                update(ArticleModel)
                .where(ArticleModel.id == article_id)
                .values(likes=ArticleModel.likes + 1)
            )
            await self.db.execute(stmt)
            await self.db.commit()
            return {"status": "liked"}

    async def update_article(self, article_id: uuid.UUID, data: ArticleUpdate) -> Article | None:
        query = (
            select(ArticleModel)
            .options(selectinload(ArticleModel.tags)) 
            .where(ArticleModel.id == article_id)
        )
        result = await self.db.execute(query)
        db_article = result.scalars().first()
        
        if not db_article:
            return None
            
        update_data = data.model_dump(exclude_unset=True)
        
        if "tags" in update_data:
            tag_slugs = update_data.pop("tags")
            if tag_slugs:
                tags_stmt = select(TagModel).where(TagModel.slug.in_(tag_slugs))
                tags_result = await self.db.execute(tags_stmt)
                new_tags = tags_result.scalars().all()
                db_article.tags = list(new_tags)
            else:
                db_article.tags = []

        for key, value in update_data.items():
            if key == "status" and hasattr(value, "value"):
                 setattr(db_article, key, value.value)
            else:
                 setattr(db_article, key, value)
        
        await self.db.commit()
        await self.db.refresh(db_article)
        
        return Article.model_validate(db_article)

    async def delete_article(self, article_id: uuid.UUID) -> bool:
        stmt = delete(ArticleModel).where(ArticleModel.id == article_id)
        result = await self.db.execute(stmt)
        await self.db.commit()
        return result.rowcount > 0

    # --- COMMENTS (Интегрировали сюда!) ---
    
    async def create_comment(self, data: CommentCreate, user_id: uuid.UUID) -> Comment:
        from src.infrastructure.models import CommentModel
        
        # 1. Создаем
        new_comment = CommentModel(
            content=data.content,
            article_id=data.article_id,
            parent_id=data.parent_id,
            author_id=user_id
        )
        self.db.add(new_comment)
        await self.db.commit()
        await self.db.refresh(new_comment)
        
        # 2. Подгружаем автора
        query = (
            select(CommentModel)
            .options(joinedload(CommentModel.author))
            .where(CommentModel.id == new_comment.id)
        )
        result = await self.db.execute(query)
        created_comment = result.scalars().first()
        
        return Comment(
            id=created_comment.id,
            content=created_comment.content,
            article_id=created_comment.article_id,
            parent_id=created_comment.parent_id,
            created_at=created_comment.created_at,
            author_id=created_comment.author_id,
            # Явно превращаем автора в Pydantic-схему
            author=User.model_validate(created_comment.author), 
            # Явно говорим, что детей пока нет
            children=[] 
        )

    async def get_comments_by_article(self, article_id: uuid.UUID) -> List[Comment]:
        # 1. Загружаем ВСЕ комментарии статьи одним плоским списком
        # Сразу грузим авторов (joinedload), чтобы не было проблем при чтении
        query = (
            select(CommentModel)
            .options(joinedload(CommentModel.author)) 
            .where(CommentModel.article_id == article_id)
            .order_by(CommentModel.created_at.asc()) # Сортируем: сначала старые (родители), потом новые
        )
        
        result = await self.db.execute(query)
        db_comments = result.scalars().all()
        
        # 2. Превращаем всё в словарь Pydantic-объектов
        comment_map = {}
        roots = []

        for row in db_comments:
            # Важно: Собираем объект вручную, чтобы разорвать связь с сессией БД
            # и гарантировать, что children=[] — это чистый список, а не запрос в базу.
            
            author_dto = User.model_validate(row.author)

            comment_dto = Comment(
                id=row.id,
                content=row.content,
                article_id=row.article_id,
                parent_id=row.parent_id,
                created_at=row.created_at,
                author_id=row.author_id,
                author=author_dto,
                children=[] # Инициализируем пустым списком
            )
            
            comment_map[comment_dto.id] = comment_dto

        # 3. Собираем дерево в памяти (Python делает это за микросекунды)
        for comment_dto in comment_map.values():
            if comment_dto.parent_id:
                # Если есть родитель — добавляем себя к нему в дети
                parent = comment_map.get(comment_dto.parent_id)
                if parent:
                    parent.children.append(comment_dto)
            else:
                # Если родителя нет — значит это корневой комментарий
                roots.append(comment_dto)
        
        # 4. Возвращаем корни (дети уже внутри них благодаря ссылкам)
        # roots[::-1] перевернет список, чтобы новые корневые комменты были сверху
        return roots[::-1]