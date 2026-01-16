# src/infrastructure/models.py

import uuid
from sqlalchemy import Column, String, Text, DateTime, Boolean, ForeignKey, Table, func
from sqlalchemy.dialects.postgresql import UUID
from src.core.database import Base
from sqlalchemy import Integer
from sqlalchemy.orm import relationship, backref

# Таблица связи Many-to-Many (Статья <-> Тег)
article_tags = Table(
    'article_tags',
    Base.metadata,
    Column('article_id', UUID(as_uuid=True), ForeignKey('articles.id'), primary_key=True),
    Column('tag_id', UUID(as_uuid=True), ForeignKey('tags.id'), primary_key=True)
)

class UserModel(Base):
    __tablename__ = "users"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    full_name = Column(String)
    avatar_url = Column(String, nullable=True)
    bio = Column(String, nullable=True)
    role = Column(String, default="user", nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class TagModel(Base):
    __tablename__ = "tags"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, unique=True, index=True)
    slug = Column(String, unique=True, index=True)
    
    # Обратная связь
    articles = relationship("ArticleModel", secondary=article_tags, back_populates="tags")

class ArticleLikeModel(Base):
    __tablename__ = "article_likes"
    
    # Составной первичный ключ: один юзер может лайкнуть статью только один раз
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), primary_key=True)
    article_id = Column(UUID(as_uuid=True), ForeignKey("articles.id"), primary_key=True)

class ArticleModel(Base):
    __tablename__ = "articles"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(String, index=True)
    slug = Column(String, unique=True, index=True)
    content = Column(Text)
    cover_image = Column(String, nullable=True)
    type = Column(String, default="article")
    views = Column(Integer, default=0)
    likes = Column(Integer, default=0)
    status = Column(String, default="draft", nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    author_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    
    # Связи
    author = relationship("UserModel")
    tags = relationship("TagModel", secondary=article_tags, back_populates="articles", lazy="selectin")

class CommentModel(Base):
    __tablename__ = "comments"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Связи
    author_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    article_id = Column(UUID(as_uuid=True), ForeignKey("articles.id"), nullable=False)
    
    # 👇 ГЛАВНОЕ ПОЛЕ: Ссылка на родительский комментарий
    parent_id = Column(UUID(as_uuid=True), ForeignKey("comments.id"), nullable=True)
    
    # ORM связи (для удобства)
    author = relationship("UserModel", backref="comments", lazy="selectin")
    # article = relationship("ArticleModel", backref="comments") # Можно добавить при желании
    
    # Магия SQLAlchemy для дерева: создаем список "детей"
    children = relationship("CommentModel", backref=backref("parent", remote_side=[id]), lazy="selectin")