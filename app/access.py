"""Зависимости FastAPI служат фильтром до входа в защищённый контроллер."""
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .domain import ErrForbidden, ErrUnauthorized
from .handling import Error

bearer = HTTPBearer(scheme_name="bearerAuth", bearerFormat="JWT", auto_error=False)
PROTECTED = {401: {"model": Error}, 403: {"model": Error}}


def authenticated(request: Request, credentials: HTTPAuthorizationCredentials = Depends(bearer)):
    if not credentials:
        raise ErrUnauthorized("Требуется Bearer-токен")
    user = request.app.state.auth.authenticate(credentials.credentials)
    request.state.user_id = user.id
    request.state.role = user.role
    return user


def librarian(user=Depends(authenticated)):
    if user.role != "librarian":
        raise ErrForbidden("Требуется роль библиотекаря")
    return user


def reader(user=Depends(authenticated)):
    if user.role != "reader":
        raise ErrForbidden("Требуется роль читателя")
    return user
