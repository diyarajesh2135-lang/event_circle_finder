from datetime import date, datetime
from datetime import date as Date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator

Req = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


def _clean_tags(tags: list[str]) -> list[str]:
    seen: dict[str, str] = {}
    for t in tags:
        t = t.strip()
        if t:
            seen.setdefault(t.lower(), t[:30])
    return list(seen.values())[:10]


class RegisterIn(BaseModel):
    name: Req = Field(max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    interest: str = Field(default="", max_length=120)
    profession: str = Field(default="", max_length=120)

    @field_validator("interest", "profession")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    email: EmailStr
    interest: str
    profession: str
    created_at: datetime


class AuthOut(BaseModel):
    token: str
    user: UserOut


class EventCreate(BaseModel):
    title: Req = Field(max_length=160)
    location: Req = Field(max_length=160)
    date: date
    visibility: str = Field(default="public", pattern="^(public|private)$")
    description: str = Field(default="", max_length=2000)
    tags: list[str] = Field(default_factory=list, max_length=20)
    capacity: int | None = Field(default=None, ge=1, le=1_000_000)
    approval_required: bool = True
    plus_ones_max: int = Field(default=2, ge=0, le=5)

    @field_validator("description")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()

    @field_validator("tags")
    @classmethod
    def _tags(cls, v: list[str]) -> list[str]:
        return _clean_tags(v)


class EventUpdate(BaseModel):
    """Partial update; omitted fields are left unchanged."""

    title: Req | None = Field(default=None, max_length=160)
    location: Req | None = Field(default=None, max_length=160)
    date: Date | None = None
    visibility: str | None = Field(default=None, pattern="^(public|private)$")
    description: str | None = Field(default=None, max_length=2000)
    tags: list[str] | None = Field(default=None, max_length=20)
    capacity: int | None = Field(default=None, ge=1, le=1_000_000)
    approval_required: bool | None = None
    plus_ones_max: int | None = Field(default=None, ge=0, le=5)

    @field_validator("tags")
    @classmethod
    def _tags(cls, v):
        return None if v is None else _clean_tags(v)


class EventOut(BaseModel):
    id: int
    title: str
    location: str
    date: date
    visibility: str
    description: str
    tags: list[str]
    capacity: int | None
    attendees: int  # approved seats (members + their guests)
    trending_score: int
    approval_required: bool
    plus_ones_max: int
    organizer_id: int | None
    host_name: str | None
    is_host: bool
    my_status: str | None
    my_guests: int


class RequestIn(BaseModel):
    guests: int = Field(default=0, ge=0, le=5)


class InviteIn(BaseModel):
    email: EmailStr


class RespondIn(BaseModel):
    accept: bool
    guests: int = Field(default=0, ge=0, le=5)


class DecisionIn(BaseModel):
    decision: Literal["approve", "decline"]


class GuestEntry(BaseModel):
    id: int
    user_id: int
    name: str
    interest: str
    profession: str
    status: str
    guests: int


class Activity(BaseModel):
    id: int
    source: str
    message: str
    created_at: datetime


class BackendInfo(BaseModel):
    role: str
    holds: str
    store: str
    configured: bool
    fallback: bool


class Stats(BaseModel):
    users: int
    events: int
    connections: int
    tags: int
    backends: list[BackendInfo]
    activity: list[Activity]
