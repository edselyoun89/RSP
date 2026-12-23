"""Пароли и подписанные токены. Сервис не зависит от HTTP."""
from datetime import timedelta
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError

from .domain import ErrNotFound, ErrUnauthorized, ErrForbidden
from .service import utcnow


class AuthService:
    def __init__(self, store, settings, clock=utcnow):
        self.store, self.settings, self.clock = store, settings, clock
        self.hasher = PasswordHasher()
        self.dummy = self.hasher.hash("unregistered account")

    def register(self, full_name, email, password):
        digest = self.hasher.hash(password)
        with self.store.transaction() as r:
            return r.users.create(full_name, email, digest)

    def login(self, email, password):
        try:
            with self.store.transaction() as r:
                user = r.users.get_by_email(email)
        except ErrNotFound:
            user = None
        try:
            self.hasher.verify(user.password_hash if user else self.dummy, password)
        except (VerificationError, InvalidHashError):
            raise ErrUnauthorized("Неверный email или пароль") from None
        if not user or user.status != "active":
            raise ErrUnauthorized("Неверный email или пароль")
        now = self.clock()
        claims = {"userId": str(user.id), "role": user.role, "iat": now,
                  "exp": now + timedelta(seconds=self.settings.ttl)}
        token = jwt.encode(claims, self.settings.secret, algorithm="HS256")
        return {"access_token": token, "expires_in": self.settings.ttl}

    def authenticate(self, token):
        try:
            claims = jwt.decode(token, self.settings.secret, algorithms=["HS256"],
                                options={"require": ["userId", "role", "exp", "iat"]})
            key = UUID(claims["userId"])
            with self.store.transaction() as r:
                user = r.users.get_by_id(key)
        except (jwt.InvalidTokenError, ErrNotFound, TypeError, ValueError, AttributeError):
            raise ErrUnauthorized("Токен недействителен") from None
        if claims["role"] != user.role or user.status != "active":
            raise ErrForbidden("Доступ отозван")
        return user
