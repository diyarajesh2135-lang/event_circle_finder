from datetime import date, datetime

from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator

Req = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


def _clean_tags(tags: list[str]) -> list[str]:
    seen: dict[str, str] = {}
    for t in tags:
        t = t.strip()
        if t:
            seen.setdefault(t.lower(), t[:30])
    return list(seen.values())[:10]


class UserCreate(BaseModel):
    name: Req = Field(max_length=120)
    email: EmailStr
    interest: str = Field(default="", max_length=120)
    profession: str = Field(default="", max_length=120)

    @field_validator("name", "interest", "profession")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    email: EmailStr
    interest: str
    profession: str
    created_at: datetime


class EventCreate(BaseModel):
    title: Req = Field(max_length=160)
    location: Req = Field(max_length=160)
    date: date
    visibility: str = Field(default="public", pattern="^(public|private)$")
    description: str = Field(default="", max_length=2000)
    tags: list[str] = Field(default_factory=list, max_length=20)
    capacity: int | None = Field(default=None, ge=1, le=1_000_000)
    organizer_id: int | None = None

    @field_validator("title", "location", "description")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()

    @field_validator("tags")
    @classmethod
    def _tags(cls, v: list[str]) -> list[str]:
        return _clean_tags(v)


class EventOut(BaseModel):
    id: int
    title: str
    location: str
    date: date
    visibility: str
    description: str
    tags: list[str]
    capacity: int | None
    attendees: int
    trending_score: int
    organizer_id: int | None


class JoinRequest(BaseModel):
    user_id: int


class JoinResult(BaseModel):
    event: EventOut
    already_joined: bool


class Activity(BaseModel):
    id: int
    source: str
    message: str
    created_at: datetime


class Stats(BaseModel):
    users: int
    events: int
    connections: int
    tags: int
    backends: dict[str, str]
    activity: list[Activity]
