"""Конфигурация приложения. Значения секретов не входят в сообщения об ошибках."""
import os
from dataclasses import dataclass, field

from dotenv import load_dotenv


def required(key):
    value = os.getenv(key)
    if not value or not value.strip():
        raise ValueError(f"{key} is required")
    return value


def number(key, maximum):
    value = required(key)
    if not value.isdecimal() or not 1 <= int(value) <= maximum:
        raise ValueError(f"{key} must be between 1 and {maximum}")
    return int(value)


@dataclass(frozen=True)
class Settings:
    connection: dict = field(repr=False)
    max_size: int

    @classmethod
    def load(cls):
        load_dotenv(".env")
        options = dict(host=required("DB_HOST"), port=number("DB_PORT", 65535),
                       dbname=required("DB_NAME"), user=required("DB_USER"),
                       password=required("DB_PASSWORD"), connect_timeout=3)
        return cls(options, number("DB_MAX_CONNS", 64))
