from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import auth, models, schemas, services
from .stores import seat_counts

router = APIRouter(prefix="/api", tags=["events"])
M = models


def _event_or_404(db: Session, event_id: int) -> models.Event:
    event = db.get(models.Event, event_id)
    if not event:
        raise HTTPException(404, "Event not found")
    return event


def _as_host(db: Session, event_id: int, user: models.User) -> models.Event:
    event = _event_or_404(db, event_id)
    if event.organizer_id != user.id:
        raise HTTPException(403, "Only the host can do this")
    return event


def _out_one(db, request, event, viewer):
    return services.build_event_outs(db, request.app.state, [event], viewer)[0]


def _approve(request: Request, db: Session, event: models.Event, att: models.Attendance, user: models.User):
    att.status = M.APPROVED
    s = request.app.state
    s.graph.connect(att.user_id, event.id)
    s.cache.incr(event.id, 1 + att.guests)
    services.log_activity(db, "NEO4J", f"{user.name} is going to {event.title}")
    services.log_activity(db, "REDIS", f"Trending signal raised for {event.title}")


@router.post("/events", response_model=schemas.EventOut, status_code=201)
def create_event(
    payload: schemas.EventCreate, request: Request,
    db: Session = Depends(auth.get_db), user: models.User = Depends(auth.current_user),
):
    event = models.Event(
        title=payload.title, location=payload.location, date=payload.date,
        visibility=payload.visibility, capacity=payload.capacity, organizer_id=user.id,
        approval_required=payload.approval_required, plus_ones_max=payload.plus_ones_max,
    )
    db.add(event)
    db.flush()
    services.log_activity(db, "POSTGRES", f"Hotspot created by {user.name}: {event.title}")
    db.commit()
    try:
        request.app.state.docs.put(event.id, payload.description, payload.tags)
        services.log_activity(db, "DOCDB", f"Metadata stored for {event.title} ({len(payload.tags)} tags)")
        db.commit()
    except Exception:  # relational row exists; metadata can be re-saved later
        request.app.state.log.exception("document store write failed for event %s", event.id)
    return _out_one(db, request, event, user)


@router.get("/events", response_model=list[schemas.EventOut])
def list_events(
    request: Request,
    q: str | None = Query(None, max_length=100),
    tag: str | None = Query(None, max_length=30),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(auth.get_db),
    viewer: models.User | None = Depends(auth.optional_user),
):
    stmt = select(models.Event).where(models.Event.visibility == "public")
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(models.Event.title.ilike(like) | models.Event.location.ilike(like))
    events = list(db.scalars(stmt.order_by(models.Event.date, models.Event.id).limit(limit)))
    out = services.build_event_outs(db, request.app.state, events, viewer)
    if tag:
        out = [e for e in out if tag.lower() in (t.lower() for t in e.tags)]
    return out


@router.get("/events/trending", response_model=list[schemas.EventOut])
def trending(
    request: Request, limit: int = Query(6, ge=1, le=20), db: Session = Depends(auth.get_db),
    viewer: models.User | None = Depends(auth.optional_user),
):
    events = list(db.scalars(select(models.Event).where(models.Event.visibility == "public")))
    out = services.build_event_outs(db, request.app.state, events, viewer)
    out.sort(key=lambda e: (e.trending_score, e.attendees, -e.id), reverse=True)
    return out[:limit]


@router.get("/events/{event_id}", response_model=schemas.EventOut)
def get_event(event_id: int, request: Request, db: Session = Depends(auth.get_db),
              viewer: models.User | None = Depends(auth.optional_user)):
    return _out_one(db, request, _event_or_404(db, event_id), viewer)


@router.patch("/events/{event_id}", response_model=schemas.EventOut)
def update_event(
    event_id: int, payload: schemas.EventUpdate, request: Request,
    db: Session = Depends(auth.get_db), user: models.User = Depends(auth.current_user),
):
    event = _as_host(db, event_id, user)
    data = payload.model_dump(exclude_unset=True)
    if "capacity" in data and data["capacity"] is not None:
        taken = seat_counts(db, [event.id]).get(event.id, 0)
        if data["capacity"] < taken:
            raise HTTPException(409, f"{taken} spots are already taken; capacity can't be lower")
    for field in ("title", "location", "date", "visibility", "capacity", "approval_required", "plus_ones_max"):
        if field in data and (data[field] is not None or field == "capacity"):
            setattr(event, field, data[field])
    services.log_activity(db, "POSTGRES", f"{user.name} updated {event.title}")
    db.commit()
    if "description" in data or "tags" in data:
        current = request.app.state.docs.get_many([event.id]).get(event.id, {})
        request.app.state.docs.put(
            event.id,
            data["description"] if data.get("description") is not None else current.get("description", ""),
            data["tags"] if data.get("tags") is not None else current.get("tags", []),
        )
    return _out_one(db, request, event, user)


@router.delete("/events/{event_id}", status_code=204)
def delete_event(event_id: int, request: Request, db: Session = Depends(auth.get_db),
                 user: models.User = Depends(auth.current_user)):
    event = _as_host(db, event_id, user)
    title, eid = event.title, event.id
    db.delete(event)  # attendances cascade
    services.log_activity(db, "POSTGRES", f"{user.name} deleted {title}")
    db.commit()
    s = request.app.state
    for cleanup in (s.docs.delete, s.cache.remove, s.graph.remove_event):
        try:
            cleanup(eid)
        except Exception:
            s.log.exception("cleanup after deleting event %s failed", eid)


@router.post("/events/{event_id}/request", response_model=schemas.EventOut)
def request_spot(
    event_id: int, payload: schemas.RequestIn, request: Request,
    db: Session = Depends(auth.get_db), user: models.User = Depends(auth.current_user),
):
    """Ask for a spot (or take it straight away if the host doesn't require approval)."""
    event = _event_or_404(db, event_id)
    if event.organizer_id == user.id:
        raise HTTPException(400, "You are hosting this event")
    if payload.guests > event.plus_ones_max:
        raise HTTPException(422, f"This event allows at most {event.plus_ones_max} guest(s) per member")
    att = db.scalar(select(M.Attendance).where(M.Attendance.user_id == user.id, M.Attendance.event_id == event.id))
    if att and att.status in (M.APPROVED, M.REQUESTED):
        return _out_one(db, request, event, user)  # idempotent
    if att and att.status == M.DECLINED:
        raise HTTPException(403, "The host declined your request for this event")
    if not att:
        att = M.Attendance(user_id=user.id, event_id=event.id)
        db.add(att)
    att.guests = payload.guests
    if event.approval_required and att.status != M.INVITED:
        att.status = M.REQUESTED
        services.log_activity(db, "POSTGRES", f"{user.name} requested an invite to {event.title}")
    else:
        services.ensure_capacity(db, event, 1 + payload.guests, att.id)
        _approve(request, db, event, att, user)
    db.commit()
    return _out_one(db, request, event, user)


@router.post("/events/{event_id}/respond", response_model=schemas.EventOut)
def respond_to_invite(
    event_id: int, payload: schemas.RespondIn, request: Request,
    db: Session = Depends(auth.get_db), user: models.User = Depends(auth.current_user),
):
    event = _event_or_404(db, event_id)
    att = db.scalar(select(M.Attendance).where(M.Attendance.user_id == user.id, M.Attendance.event_id == event.id))
    if not att or att.status != M.INVITED:
        raise HTTPException(409, "You have no pending invite for this event")
    if payload.accept:
        if payload.guests > event.plus_ones_max:
            raise HTTPException(422, f"This event allows at most {event.plus_ones_max} guest(s) per member")
        att.guests = payload.guests
        services.ensure_capacity(db, event, 1 + payload.guests, att.id)
        _approve(request, db, event, att, user)
    else:
        att.status = M.DECLINED
    db.commit()
    return _out_one(db, request, event, user)


@router.post("/events/{event_id}/cancel", response_model=schemas.EventOut)
def cancel(event_id: int, request: Request, db: Session = Depends(auth.get_db),
           user: models.User = Depends(auth.current_user)):
    event = _event_or_404(db, event_id)
    att = db.scalar(select(M.Attendance).where(M.Attendance.user_id == user.id, M.Attendance.event_id == event.id))
    if att and att.status in M.ACTIVE_STATUSES:
        was_approved = att.status == M.APPROVED
        att.status = M.CANCELLED
        if was_approved:
            request.app.state.graph.disconnect(user.id, event.id)
        services.log_activity(db, "POSTGRES", f"{user.name} cancelled for {event.title}")
        db.commit()
    return _out_one(db, request, event, user)


@router.post("/events/{event_id}/invite", response_model=schemas.GuestEntry, status_code=201)
def invite(event_id: int, payload: schemas.InviteIn, db: Session = Depends(auth.get_db),
           user: models.User = Depends(auth.current_user)):
    event = _as_host(db, event_id, user)
    target = db.scalar(select(models.User).where(models.User.email == payload.email.lower()))
    if not target:
        raise HTTPException(404, "No member with that email")
    if target.id == user.id:
        raise HTTPException(400, "You are the host")
    att = db.scalar(select(M.Attendance).where(M.Attendance.user_id == target.id, M.Attendance.event_id == event.id))
    if att is None:
        att = M.Attendance(user_id=target.id, event_id=event.id, status=M.INVITED)
        db.add(att)
    elif att.status in (M.DECLINED, M.CANCELLED):
        att.status = M.INVITED
    elif att.status == M.REQUESTED:
        att.status = M.INVITED
    services.log_activity(db, "POSTGRES", f"{user.name} invited {target.name} to {event.title}")
    db.commit()
    return _guest_entry(att, target)


def _guest_entry(att: models.Attendance, u: models.User) -> schemas.GuestEntry:
    return schemas.GuestEntry(
        id=att.id, user_id=u.id, name=u.name, interest=u.interest, profession=u.profession,
        status=att.status, guests=att.guests,
    )


@router.get("/events/{event_id}/requests", response_model=list[schemas.GuestEntry])
def list_requests(event_id: int, db: Session = Depends(auth.get_db), user: models.User = Depends(auth.current_user)):
    _as_host(db, event_id, user)
    rows = db.execute(
        select(M.Attendance, M.User).join(M.User, M.User.id == M.Attendance.user_id)
        .where(M.Attendance.event_id == event_id, M.Attendance.status != M.CANCELLED)
        .order_by(M.Attendance.id)
    ).all()
    return [_guest_entry(a, u) for a, u in rows]


@router.post("/events/{event_id}/requests/{attendance_id}/decision", response_model=schemas.GuestEntry)
def decide(
    event_id: int, attendance_id: int, payload: schemas.DecisionIn, request: Request,
    db: Session = Depends(auth.get_db), user: models.User = Depends(auth.current_user),
):
    event = _as_host(db, event_id, user)
    att = db.get(M.Attendance, attendance_id)
    if not att or att.event_id != event.id:
        raise HTTPException(404, "Request not found")
    if att.status != M.REQUESTED:
        raise HTTPException(409, "This request has already been handled")
    guest = db.get(M.User, att.user_id)
    if payload.decision == "approve":
        services.ensure_capacity(db, event, 1 + att.guests, att.id)
        _approve(request, db, event, att, guest)
    else:
        att.status = M.DECLINED
        services.log_activity(db, "POSTGRES", f"Request from {guest.name} declined for {event.title}")
    db.commit()
    return _guest_entry(att, guest)


@router.get("/events/{event_id}/guests", response_model=list[schemas.GuestEntry])
def guest_list(event_id: int, db: Session = Depends(auth.get_db), user: models.User = Depends(auth.current_user)):
    """Visible to the host and to approved guests only."""
    event = _event_or_404(db, event_id)
    if event.organizer_id != user.id:
        mine = db.scalar(select(M.Attendance).where(
            M.Attendance.user_id == user.id, M.Attendance.event_id == event_id, M.Attendance.status == M.APPROVED))
        if not mine:
            raise HTTPException(403, "The guest list is visible to people who are going")
    rows = db.execute(
        select(M.Attendance, M.User).join(M.User, M.User.id == M.Attendance.user_id)
        .where(M.Attendance.event_id == event_id, M.Attendance.status == M.APPROVED).order_by(M.Attendance.id)
    ).all()
    return [_guest_entry(a, u) for a, u in rows]


@router.get("/me/events", response_model=list[schemas.EventOut])
def my_events(request: Request, db: Session = Depends(auth.get_db), user: models.User = Depends(auth.current_user)):
    ids = select(M.Attendance.event_id).where(M.Attendance.user_id == user.id, M.Attendance.status.in_(M.ACTIVE_STATUSES))
    events = list(db.scalars(select(M.Event).where((M.Event.id.in_(ids)) | (M.Event.organizer_id == user.id)).order_by(M.Event.date)))
    return services.build_event_outs(db, request.app.state, events, user)


@router.get("/me/recommendations", response_model=list[schemas.EventOut])
def recommendations(
    request: Request, limit: int = Query(5, ge=1, le=20),
    db: Session = Depends(auth.get_db), user: models.User = Depends(auth.current_user),
):
    events = services.recommend_events(db, request.app.state, user, limit)
    return services.build_event_outs(db, request.app.state, events, user)
