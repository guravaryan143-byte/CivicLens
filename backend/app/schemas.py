"""Request/response models for the HTTP API."""
from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from .enums import Category, Language, PriorityLevel, Status, Visibility

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def clean_text(value: str | None) -> str | None:
    if value is None:
        return None
    return _CONTROL.sub("", value).strip()


class _Base(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class RegisterIn(_Base):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=80)
    password: str = Field(min_length=8, max_length=128)
    preferred_language: Language = Language.EN

    @field_validator("full_name")
    @classmethod
    def _name(cls, v: str) -> str:
        return clean_text(v) or v


class LoginIn(_Base):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class UpdateMeIn(_Base):
    full_name: str | None = Field(default=None, min_length=2, max_length=80)
    preferred_language: Language | None = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    full_name: str
    role: str
    preferred_language: str
    department: str | None = None
    is_demo: bool = False


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ConfirmIn(_Base):
    draft_id: str = Field(min_length=8, max_length=64)
    decision: Literal["create", "support_existing"] = "create"
    category: Category | None = None
    existing_public_id: str | None = Field(default=None, max_length=20)
    confirm_not_civic: bool = False


class _Note(_Base):
    note: str | None = Field(default=None, max_length=1000)

    @field_validator("note")
    @classmethod
    def _clean(cls, v):
        return clean_text(v) or None


class StatusIn(_Note):
    status: Status


class AssignIn(_Note):
    officer_id: int | None = None


class CategoryIn(_Note):
    category: Category


class SeverityIn(_Base):
    severity: int = Field(ge=1, le=5)
    note: str = Field(min_length=3, max_length=500)


class PriorityIn(_Note):
    override_level: PriorityLevel | None = None


class NoteIn(_Base):
    note: str = Field(min_length=1, max_length=1000)
    visibility: Visibility = Visibility.INTERNAL

    @field_validator("note")
    @classmethod
    def _clean(cls, v):
        return clean_text(v) or ""


class MergeIn(_Note):
    into_public_id: str = Field(min_length=3, max_length=20)


class BriefIn(_Base):
    days: int = Field(default=30, ge=7, le=90)
    language: Language = Language.EN
