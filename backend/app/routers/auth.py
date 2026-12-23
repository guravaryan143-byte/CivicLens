from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..enums import Role
from ..errors import AppError
from ..models import User
from ..schemas import LoginIn, RegisterIn, TokenOut, UpdateMeIn, UserOut
from ..security import (create_access_token, current_user, hash_password, validate_password_strength,
                        verify_password)

router = APIRouter(prefix="/auth", tags=["auth"])
_DUMMY_HASH = hash_password("not-a-real-password-1")  # equalises timing for unknown emails


def user_out(user: User) -> UserOut:
    return UserOut(id=user.id, email=user.email, full_name=user.full_name, role=user.role,
                   preferred_language=user.preferred_language,
                   department=user.department.code if user.department else None, is_demo=user.is_demo)


def _token(request: Request, user: User) -> TokenOut:
    s = request.app.state.settings
    return TokenOut(access_token=create_access_token(user, s.secret_key.get_secret_value(), s.access_token_minutes),
                    user=user_out(user))


def _ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.post("/register", response_model=TokenOut, status_code=201)
def register(payload: RegisterIn, request: Request, db: Session = Depends(get_db)):
    request.app.state.limiters["register"].check(_ip(request))
    validate_password_strength(payload.password)
    email = payload.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise AppError(409, "email_taken", "An account with this email already exists.")
    user = User(email=email, full_name=payload.full_name, password_hash=hash_password(payload.password),
                role=Role.CITIZEN.value, preferred_language=payload.preferred_language.value)
    db.add(user)
    db.commit()
    return _token(request, user)


@router.post("/login", response_model=TokenOut)
def login(payload: LoginIn, request: Request, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    request.app.state.limiters["login"].check(f"{_ip(request)}|{email}")
    user = db.scalar(select(User).where(User.email == email))
    ok = verify_password(payload.password, user.password_hash if user else _DUMMY_HASH)
    if not (user and ok and user.is_active):
        raise AppError(401, "invalid_credentials", "Email or password is incorrect.")
    return _token(request, user)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user_out(user)


@router.patch("/me", response_model=UserOut)
def update_me(payload: UpdateMeIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if payload.full_name is not None:
        user.full_name = payload.full_name
    if payload.preferred_language is not None:
        user.preferred_language = payload.preferred_language.value
    db.commit()
    return user_out(user)
