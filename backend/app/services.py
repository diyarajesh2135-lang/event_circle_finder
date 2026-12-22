from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import models, schemas


def log_activity(db: Session, source: str, message: str) -> None:
    db.add(models.Activity(source=source, message=message[:300]))


def event_to_out(
    event: models.Event, attendees: int, docs: dict[int, dict], scores: dict[int, int]
) -> schemas.EventOut:
    doc = docs.get(event.id, {})
    return schemas.EventOut(
        id=event.id,
        title=event.title,
        location=event.location,
        date=event.date,
        visibility=event.visibility,
        description=doc.get("description", ""),
        tags=doc.get("tags", []),
        capacity=event.capacity,
        attendees=attendees,
        trending_score=scores.get(event.id, 0),
        organizer_id=event.organizer_id,
    )


def attendee_counts(db: Session) -> dict[int, int]:
    rows = db.execute(
        select(models.Attendance.event_id, func.count()).group_by(models.Attendance.event_id)
    ).all()
    return {event_id: n for event_id, n in rows}


def sql_recommendations(db: Session, user_id: int, limit: int) -> list[int]:
    """Events joined by people who share at least one event with this user."""
    mine = select(models.Attendance.event_id).where(models.Attendance.user_id == user_id)
    peers = (
        select(models.Attendance.user_id)
        .where(models.Attendance.event_id.in_(mine), models.Attendance.user_id != user_id)
        .distinct()
    )
    rows = db.execute(
        select(models.Attendance.event_id, func.count(models.Attendance.user_id).label("peers"))
        .where(models.Attendance.user_id.in_(peers), models.Attendance.event_id.not_in(mine))
        .group_by(models.Attendance.event_id)
        .order_by(func.count(models.Attendance.user_id).desc(), models.Attendance.event_id)
        .limit(limit)
    ).all()
    return [r[0] for r in rows]


def put_doc(db: Session, event_id: int, description: str, tags: list[str]) -> None:
    doc = db.get(models.EventDoc, event_id)
    if doc:
        doc.description, doc.tags = description, tags
    else:
        db.add(models.EventDoc(event_id=event_id, description=description, tags=tags))


def all_docs(db: Session) -> dict[int, dict]:
    return {
        d.event_id: {"description": d.description, "tags": d.tags or []}
        for d in db.scalars(select(models.EventDoc))
    }
