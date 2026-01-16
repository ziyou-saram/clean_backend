# export_openapi.py
import json
from src.main import app

# Генерируем схему
openapi_data = app.openapi()

# Сохраняем в файл
with open("openapi.json", "w", encoding="utf-8") as f:
    json.dump(openapi_data, f, ensure_ascii=False, indent=2)

print("✅ openapi.json успешно создан! Скорми его Antigravity.")