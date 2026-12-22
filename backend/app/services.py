from datetime import date

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import models, schemas
from .stores import seat_counts


def log_activity(db: Session, source: str, message: str) -> None:
    db.add(models.Activity(source=source, message=message[:300]))


def build_event_outs(
    db: Session, state, events: list[models.Event], viewer: models.User | None
) -> list[schemas.EventOut]:
    ids = [e.id for e in events]
    if not ids:
        return []
    seats = seat_counts(db, ids)
    docs = state.docs.get_many(ids)
    scores = state.cache.scores()
    host_ids = {e.organizer_id for e in events if e.organizer_id}
    hosts = {u.id: u.name for u in db.scalars(select(models.User).where(models.User.id.in_(host_ids)))} if host_ids else {}
    mine: dict[int, models.Attendance] = {}
    if viewer:
        rows = db.scalars(
            select(models.Attendance).where(
                models.Attendance.user_id == viewer.id, models.Attendance.event_id.in_(ids)
            )
        )
        mine = {a.event_id: a for a in rows}
    out = []
    for e in events:
        doc = docs.get(e.id, {})
        att = mine.get(e.id)
        out.append(
            schemas.EventOut(
                id=e.id, title=e.title, location=e.location, date=e.date, visibility=e.visibility,
                description=doc.get("description", ""), tags=doc.get("tags", []),
                capacity=e.capacity, attendees=seats.get(e.id, 0), trending_score=scores.get(e.id, 0),
                approval_required=e.approval_required, plus_ones_max=e.plus_ones_max,
                organizer_id=e.organizer_id, host_name=hosts.get(e.organizer_id),
                is_host=bool(viewer and e.organizer_id == viewer.id),
                my_status=att.status if att else None, my_guests=att.guests if att else 0,
            )
        )
    return out


def ensure_capacity(db: Session, event: models.Event, extra_seats: int, exclude_attendance_id: int | None = None) -> None:
    if event.capacity is None:
        return
    taken = seat_counts(db, [event.id]).get(event.id, 0)
    if exclude_attendance_id is not None:
        prior = db.get(models.Attendance, exclude_attendance_id)
        if prior and prior.status == models.APPROVED:
            taken -= 1 + prior.guests
    if taken + extra_seats > event.capacity:
        raise HTTPException(409, "Not enough spots left for this event")


def sql_peer_scores(db: Session, user_id: int) -> dict[int, int]:
    """event_id -> number of peers (people sharing an approved event with the user) going."""
    A = models.Attendance
    mine_approved = select(A.event_id).where(A.user_id == user_id, A.status == models.APPROVED)
    peers = select(A.user_id).where(A.event_id.in_(mine_approved), A.user_id != user_id, A.status == models.APPROVED).distinct()
    rows = db.execute(
        select(A.event_id, func.count(A.user_id)).where(A.user_id.in_(peers), A.status == models.APPROVED).group_by(A.event_id)
    ).all()
    return {eid: n for eid, n in rows}


def recommend_events(db: Session, state, user: models.User, limit: int) -> list[models.Event]:
    """Blend of graph signal and content signal.

    score = 3 * (peers going, from Neo4j when enabled else SQL)
          + 2 * (tags shared with events you are going to)
          + 1 * (your stated interest appears in the event's tags or title)
    Only upcoming public events you have no active relationship with are considered.
    """
    A = models.Attendance
    peer = dict(state.graph.recommend(user.id, 100) or []) if state.graph.enabled else None
    if peer is None:
        peer = sql_peer_scores(db, user.id)
    active = set(db.scalars(select(A.event_id).where(A.user_id == user.id, A.status.in_(models.ACTIVE_STATUSES))))
    hosted = set(db.scalars(select(models.Event.id).where(models.Event.organizer_id == user.id)))
    going = set(db.scalars(select(A.event_id).where(A.user_id == user.id, A.status == models.APPROVED)))
    candidates = list(db.scalars(
        select(models.Event).where(
            models.Event.visibility == "public", models.Event.date >= today(),
            models.Event.id.not_in(active | hosted) if (active | hosted) else True,
        )
    ))
    docs = state.docs.get_many([e.id for e in candidates] + list(going))
    my_tags = {t.lower() for eid in going for t in docs.get(eid, {}).get("tags", [])}
    interest = (user.interest or "").strip().lower()
    scored = []
    for e in candidates:
        tags = {t.lower() for t in docs.get(e.id, {}).get("tags", [])}
        score = 3 * peer.get(e.id, 0) + 2 * len(tags & my_tags)
        if interest and (any(interest in t or t in interest for t in tags) or interest in e.title.lower()):
            score += 1
        if score > 0:
            scored.append((score, e))
    scored.sort(key=lambda x: (-x[0], x[1].date, x[1].id))
    return [e for _, e in scored[:limit]]


def approved_pairs(db: Session) -> list[tuple[int, int]]:
    rows = db.execute(
        select(models.Attendance.user_id, models.Attendance.event_id).where(models.Attendance.status == models.APPROVED)
    ).all()
    return [(u, e) for u, e in rows]


def today() -> date:
    return date.today()
