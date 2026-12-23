"""Создать локальный .env, не меняя существующие настройки."""
from pathlib import Path
import secrets

path = Path(__file__).with_name(".env")
example = path.with_name(".env.example")
if not path.exists():
    content = example.read_text(encoding="utf-8")
    content = content.replace("DB_PASSWORD=\n", "DB_PASSWORD=" + secrets.token_hex(24) + "\n")
    content = content.replace("JWT_SECRET=\n", "JWT_SECRET=" + secrets.token_hex(32) + "\n")
    with path.open("x", encoding="utf-8") as file:
        file.write(content)
    print("Created .env")
else:
    existing = path.read_text(encoding="utf-8").splitlines()
    if not any(row.startswith("JWT_SECRET=") for row in existing):
        with path.open("a", encoding="utf-8") as file:
            file.write("\nJWT_SECRET=" + secrets.token_hex(32) + "\n")
            if not any(row.startswith("JWT_TTL=") for row in existing):
                file.write("JWT_TTL=3600\n")
    print("Existing settings preserved")
