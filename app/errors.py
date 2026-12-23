"""Единое отображение доменных исключений в HTTP."""
from fastapi.responses import JSONResponse

from .domain import ErrNotFound, ErrConflict, ErrAlreadyExists, ErrInvalidInput, DomainError

CODES = {
    ErrInvalidInput: (400, "INVALID_INPUT"),
    ErrNotFound: (404, "NOT_FOUND"),
    ErrConflict: (409, "CONFLICT"),
    ErrAlreadyExists: (409, "CONFLICT"),
}


def install(api):
    @api.exception_handler(DomainError)
    async def business_error(request, exc):
        status, code = CODES[type(exc)]
        return JSONResponse({"code": code, "message": str(exc)}, status_code=status)
