# src/main.py

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from src.presentation.auth_router import router as auth_router
from src.presentation.api import articles
from src.core.config import settings
from fastapi.staticfiles import StaticFiles
import os
from src.presentation.api import media
from src.presentation.api import comments
from src.presentation.api import users
from src.presentation.api import admin

app = FastAPI(title=settings.PROJECT_NAME)

origins = [
    "http://localhost:3000", # Твой будущий фронтенд
    "http://127.0.0.1:3000",
    "http://localhost:8000", # На всякий случай (Swagger)
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if not os.path.exists("media"):
    os.makedirs("media")

app.mount("/media", StaticFiles(directory="media"), name="media")
app.include_router(auth_router, prefix=f"{settings.API_V1_STR}/auth", tags=["Auth"])
app.include_router(users.router, prefix=f"{settings.API_V1_STR}/users", tags=["Users"])
app.include_router(articles.router, prefix=f"{settings.API_V1_STR}/articles", tags=["Articles"])
app.include_router(comments.router, prefix=f"{settings.API_V1_STR}/comments", tags=["Comments"])
app.include_router(media.router, prefix=f"{settings.API_V1_STR}/media", tags=["Media"])
app.include_router(admin.router, prefix="/api/v1/admin", tags=["Admin"])

@app.get("/health")
def health():
    return {"status": "ok"}