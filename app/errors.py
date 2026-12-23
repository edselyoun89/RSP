"""Единое отображение доменных исключений в HTTP."""


from .domain import ErrNotFound, ErrConflict, ErrAlreadyExists, ErrInvalidInput, ErrUnauthorized, ErrForbidden

CODES = {
    ErrUnauthorized: (401, "UNAUTHORIZED"),
    ErrForbidden: (403, "FORBIDDEN"),
    ErrInvalidInput: (400, "INVALID_INPUT"),
    ErrNotFound: (404, "NOT_FOUND"),
    ErrConflict: (409, "CONFLICT"),
    ErrAlreadyExists: (409, "CONFLICT"),
}
