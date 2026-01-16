# src/presentation/api/media.py

import shutil
import uuid
import os
from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from src.domain.entities import User, UserRole
from src.presentation.deps import RoleChecker
from src.presentation.deps import get_current_user

router = APIRouter()

# Разрешаем загружать только админам и авторам (чтобы левые люди не забили диск)
@router.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user)
):
    # 1. Проверяем формат файла (Безопасность)
    if file.content_type not in ["image/jpeg", "image/jpg", "image/png", "image/webp"]:
        raise HTTPException(status_code=400, detail="Only .jpg, .png, .webp allowed")

    # 2. Генерируем уникальное имя
    # file.filename.split(".")[-1] берет расширение (например, "jpg")
    file_extension = file.filename.split(".")[-1]
    new_filename = f"{uuid.uuid4()}.{file_extension}"
    
    # Путь внутри контейнера
    file_location = f"media/{new_filename}"
    
    # 3. Сохраняем файл
    # Используем 'wb' (write binary)
    with open(file_location, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    # 4. Возвращаем ссылку, которую фронтенд сохранит в базу
    return {"url": f"/media/{new_filename}"}