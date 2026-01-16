# src/presentation/auth_router.py

import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, EmailStr

from src.core.database import get_db
from src.infrastructure.repositories import PostgresUserRepository
from src.core.security import get_password_hash, verify_password, create_access_token
from src.domain.entities import User, UserRole

router = APIRouter()

# DTOs
class UserCreate(BaseModel):
    email: EmailStr
    password: str
    full_name: str | None = None

class LoginRequest(BaseModel): # Для удобства разделим модели
    email: EmailStr
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str

@router.post("/register", response_model=User)
async def register(data: UserCreate, db: AsyncSession = Depends(get_db)):
    repo = PostgresUserRepository(db)
    
    if await repo.get_by_email(data.email):
        raise HTTPException(status_code=400, detail="Email already registered")
    
    # Создаем сущность
    new_user = User(
        id=uuid.uuid4(),
        email=data.email,
        full_name=data.full_name,
        role=UserRole.USER,
        created_at=None # БД проставит
    )
    
    return await repo.create(new_user, get_password_hash(data.password))

@router.post("/login", response_model=Token)
async def login(
    data: LoginRequest, # 👈 Принимаем JSON
    db: AsyncSession = Depends(get_db)
):
    repo = PostgresUserRepository(db)
    user_model = await repo.get_user_with_hash(data.email)
    
    if not user_model or not verify_password(data.password, user_model.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
        
    access_token = create_access_token(subject=user_model.id)
    return {"access_token": access_token, "token_type": "bearer"}

# --- ЛОГИН 2: FORM DATA (Специально для Swagger Authorize) ---
@router.post("/swagger-login", response_model=Token, include_in_schema=False)
async def swagger_login(
    form_data: OAuth2PasswordRequestForm = Depends(), # 👈 Принимаем Форму
    db: AsyncSession = Depends(get_db)
):
    """Этот метод скрыт из доки, но нужен для работы кнопки Authorize"""
    repo = PostgresUserRepository(db)
    # В OAuth2 username = email
    user_model = await repo.get_user_with_hash(form_data.username)
    
    if not user_model or not verify_password(form_data.password, user_model.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
        
    access_token = create_access_token(subject=user_model.id)
    return {"access_token": access_token, "token_type": "bearer"}