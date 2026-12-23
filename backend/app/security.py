"""Password hashing, JWT handling and role-based access dependencies."""
from __future__ import annotations

import base64
import hashlib
import re
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import get_db
from .enums import Role
from .errors import AppError, forbidden
from .models import User

_bearer = HTTPBearer(auto_error=False)
ALGORITHM = "HS256"
_PASSWORD_RE = re.compile(r"^(?=.*[A-Za-z])(?=.*\d).{8,128}$")


def validate_password_strength(password: str) -> None:
    if not _PASSWORD_RE.match(password):
        raise AppError(422, "weak_password",
                       "Password must be 8–128 characters and include a letter and a digit.")


def _prehash(password: str) -> bytes:
    # SHA-256 first so bcrypt's 72-byte limit never truncates or rejects long passphrases.
    return base64.b64encode(hashlib.sha256(password.encode("utf-8")).digest())


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_prehash(password), bcrypt.gensalt(rounds=12)).decode("ascii")


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(_prehash(password), hashed.encode("ascii"))
    except ValueError:
        return False


def create_access_token(user: User, secret: str, minutes: int) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user.id), "iat": now, "exp": now + timedelta(minutes=minutes)}
    return jwt.encode(payload, secret, algorithm=ALGORITHM)


def _decode(token: str, secret: str) -> int:
    try:
        payload = jwt.decode(token, secret, algorithms=[ALGORITHM])
        return int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise AppError(401, "unauthorized", "Your session is invalid or has expired. Please sign in again.",
                       headers={"WWW-Authenticate": "Bearer"})


def _load_user(request: Request, db: Session, creds: HTTPAuthorizationCredentials | None) -> User | None:
    if creds is None:
        return None
    user_id = _decode(creds.credentials, request.app.state.settings.secret_key.get_secret_value())
    user = db.scalar(select(User).where(User.id == user_id))
    if user is None or not user.is_active:  # role/active flag always come from the database
        raise AppError(401, "unauthorized", "This account is not available.")
    return user


def optional_user(request: Request, db: Session = Depends(get_db),
                  creds: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> User | None:
    return _load_user(request, db, creds)


def current_user(request: Request, db: Session = Depends(get_db),
                 creds: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> User:
    user = _load_user(request, db, creds)
    if user is None:
        raise AppError(401, "unauthorized", "Please sign in to continue.",
                       headers={"WWW-Authenticate": "Bearer"})
    return user


def require_citizen(user: User = Depends(current_user)) -> User:
    if user.role != Role.CITIZEN:
        raise forbidden("This action is for citizen accounts.")
    return user


def require_officer(user: User = Depends(current_user)) -> User:
    if user.role != Role.OFFICER:
        raise forbidden("Officer access required.")
    return user
