"""Единая граница HTTP. Не включаем сырые входные данные в ответ и журнал."""
import json
import logging
from time import perf_counter
from datetime import datetime, timezone
from uuid import uuid4

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException

from .domain import DomainError
from .errors import CODES

log = logging.getLogger("uvicorn.error")


class Detail(BaseModel):
    field: str
    issue: str


class Problem(BaseModel):
    code: str
    message: str
    details: list[Detail]
    requestId: str
    timestamp: datetime


class Error(BaseModel):
    error: Problem


def failure(request, status, code, message, details=None):
    item = Problem(code=code, message=message, details=details or [],
                   requestId=request.state.request_id, timestamp=datetime.now(timezone.utc))
    return JSONResponse(Error(error=item).model_dump(mode="json"), status_code=status)


def install(api):
    @api.middleware("http")
    async def identify(request, call_next):
        request.state.request_id = str(uuid4())
        start = perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            log.exception("requestId=%s unhandled failure", request.state.request_id)
            response = failure(request, 500, "INTERNAL_ERROR", "Internal server error")
        response.headers["X-Request-ID"] = request.state.request_id
        # Параметры запроса, заголовки и тело в журнал не передаются.
        route = request.scope.get("route")
        log.info(json.dumps({
            "requestId": request.state.request_id, "method": request.method,
            "path": route.path if route else "<unknown>", "status": response.status_code,
            "durationMs": round((perf_counter() - start) * 1000, 2),
        }, separators=(",", ":")))
        return response

    @api.exception_handler(DomainError)
    async def business(request, exc):
        status, code = CODES[type(exc)]
        response = failure(request, status, code, str(exc))
        if status == 401:
            response.headers["WWW-Authenticate"] = "Bearer"
        return response

    @api.exception_handler(RequestValidationError)
    async def validation(request, exc):
        details, malformed = [], False
        for error in exc.errors():
            kind = error["type"]
            if kind in {"extra_forbidden", "json_invalid", "model_attributes_type"} or (
                error["loc"][0] == "body" and kind.endswith("_type")
            ):
                malformed = True
            path = ".".join(map(str, error["loc"][1:])) or "body"
            details.append(Detail(field=path, issue=error["msg"]))
        code = "MALFORMED_JSON" if malformed else "VALIDATION_ERROR"
        return failure(request, 400, code, "Request validation failed", details)

    @api.exception_handler(HTTPException)
    async def protocol(request, exc):
        code = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}.get(exc.status_code, "HTTP_ERROR")
        return failure(request, exc.status_code, code, "Request rejected")


def customize_schema(api):
    """Синхронизируем документацию с заменой стандартного ответа 422 на 400."""
    original = api.openapi

    def contract():
        doc = original()
        for name in ("HTTPValidationError", "ValidationError"):
            doc["components"]["schemas"].pop(name, None)
        for path in doc["paths"].values():
            for operation in path.values():
                responses = operation["responses"]
                responses.pop("422", None)
                if "201" in responses:
                    responses["201"]["headers"] = {
                        "Location": {"description": "Адрес нового ресурса", "schema": {"type": "string"}}}
                for response in responses.values():
                    response.setdefault("headers", {})["X-Request-ID"] = {
                        "description": "Идентификатор запроса", "schema": {"type": "string"}}
        return doc

    api.openapi = contract
