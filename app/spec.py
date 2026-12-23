"""Экспорт того же контракта, который публикует сервер."""
from pathlib import Path
import yaml
from .main import create_app


def schema():
    return create_app().openapi()


if __name__ == "__main__":
    result = yaml.safe_dump(schema(), sort_keys=False, allow_unicode=True)
    Path("openapi.yaml").write_text(result, encoding="utf-8")
