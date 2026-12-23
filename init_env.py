"""Создать локальный .env, не меняя существующие настройки."""
from pathlib import Path
import secrets

path = Path(__file__).with_name(".env")
example = path.with_name(".env.example")
if not path.exists():
    content = example.read_text(encoding="utf-8")
    content = content.replace("DB_PASSWORD=\n", "DB_PASSWORD=" + secrets.token_hex(24) + "\n")
    with path.open("x", encoding="utf-8") as file:
        file.write(content)
    print("Created .env")
else:
    print("Keeping existing .env")
