"""Точка сборки сервера. Старая демонстрация ЛР3 остаётся в lab3/app."""
import os
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, Response
from typing import Literal
from pydantic import BaseModel

from .controller import router
from .service import Library
from .handling import Error, install, customize_schema
from .config import Settings, TokenSettings
from .auth import AuthService
from .repository import Postgres
from .database import available, connect


class Health(BaseModel):
    status: Literal["UP", "DOWN"]
    db: Literal["UP", "DOWN"]


def create_app(settings=None):
    @asynccontextmanager
    async def lifespan(api):
        tokens = TokenSettings.load()
        pool = connect(settings or Settings.load())
        try:
            api.state.pool = pool
            api.state.store = Postgres(pool)
            api.state.service = Library(api.state.store)
            api.state.auth = AuthService(api.state.store, tokens)
            yield
        finally:
            pool.close()

    api = FastAPI(title="Электронная библиотека", version="2.0.0", lifespan=lifespan)

    @api.get("/health", responses={503: {"model": Health}})
    @api.get("/api/v1/health", responses={503: {"model": Health}})
    def health(response: Response) -> Health:
        if not available(api.state.pool):
            response.status_code = 503
            return Health(status="DOWN", db="DOWN")
        return Health(status="UP", db="UP")

    install(api)
    replies = {status: {"model": Error} for status in (400, 404, 409, 500)}
    api.include_router(router, responses=replies)
    customize_schema(api)
    return api


if __name__ == "__main__":
    settings = Settings.load()
    uvicorn.run(create_app(settings), host=os.getenv("HTTP_HOST", "127.0.0.1"),
                port=int(os.getenv("HTTP_PORT", "8080")), access_log=False)
