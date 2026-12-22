import logging
from contextlib import asynccontextmanager
from datetime import date, timedelta

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import models, schemas, services
from .config import Settings
from .db import Base, make_engine, make_session_factory
from .ratelimit import RateLimitMiddleware
from .stores import GraphMirror, TrendingCache

log = logging.getLogger("eventcircle")

DEMO_EVENTS = [
    ("AI Builders Circle", "Bangalore", 21, ["AI", "Machine Learning", "Startups"],
     "A meetup for AI founders and developers discussing emerging trends and collaboration."),
    ("Finance Summit", "Mumbai", 35, ["Finance", "Fintech", "Venture Capital"],
     "Investors, analysts and fintech founders networking over the year's biggest themes."),
    ("Anime & Cosplay Meetup", "Chennai", 14, ["Anime", "Cosplay", "Gaming"],
     "Anime and cosplay fans, creators and gamers socialising at themed events."),
]


def get_db(request: Request):
    db = request.app.state.session_factory()
    try:
        yield db
    finally:
        db.close()


router = APIRouter(prefix="/api")


def _out_all(request: Request, db: Session, events: list[models.Event]) -> list[schemas.EventOut]:
    docs = services.all_docs(db)
    scores = request.app.state.cache.scores()
    counts = services.attendee_counts(db)
    return [services.event_to_out(e, counts.get(e.id, 0), docs, scores) for e in events]


@router.get("/health")
def health(request: Request):
    s = request.app.state
    return {"status": "ok", "cache": s.cache.kind, "graph": s.graph.kind}


@router.post("/users", response_model=schemas.UserOut, status_code=201)
def create_user(payload: schemas.UserCreate, db: Session = Depends(get_db)):
    user = models.User(**{**payload.model_dump(), "email": payload.email.lower()})
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account with this email already exists")
    services.log_activity(db, "POSTGRES", f"New member onboarded: {user.name}")
    db.commit()
    return user


@router.get("/users/{user_id}", response_model=schemas.UserOut)
def get_user(user_id: int, db: Session = Depends(get_db)):
    user = db.get(models.User, user_id)
    if not user:
        raise HTTPException(404, "User not found")
    return user


@router.get("/users/{user_id}/events", response_model=list[schemas.EventOut])
def user_events(user_id: int, request: Request, db: Session = Depends(get_db)):
    if not db.get(models.User, user_id):
        raise HTTPException(404, "User not found")
    events = db.scalars(
        select(models.Event)
        .join(models.Attendance, models.Attendance.event_id == models.Event.id)
        .where(models.Attendance.user_id == user_id)
        .order_by(models.Event.date)
    ).all()
    return _out_all(request, db, list(events))


@router.get("/users/{user_id}/recommendations", response_model=list[schemas.EventOut])
def recommendations(
    user_id: int, request: Request, limit: int = Query(5, ge=1, le=20), db: Session = Depends(get_db)
):
    if not db.get(models.User, user_id):
        raise HTTPException(404, "User not found")
    ids = request.app.state.graph.recommend(user_id, limit)
    if ids is None:
        ids = services.sql_recommendations(db, user_id, limit)
    if not ids:
        return []
    events = {e.id: e for e in db.scalars(select(models.Event).where(models.Event.id.in_(ids)))}
    return _out_all(request, db, [events[i] for i in ids if i in events])


@router.post("/events", response_model=schemas.EventOut, status_code=201)
def create_event(payload: schemas.EventCreate, request: Request, db: Session = Depends(get_db)):
    if payload.organizer_id is not None and not db.get(models.User, payload.organizer_id):
        raise HTTPException(404, "Organizer not found")
    event = models.Event(
        title=payload.title,
        location=payload.location,
        date=payload.date,
        visibility=payload.visibility,
        capacity=payload.capacity,
        organizer_id=payload.organizer_id,
    )
    db.add(event)
    db.flush()
    services.put_doc(db, event.id, payload.description, payload.tags)
    services.log_activity(db, "POSTGRES", f"Event committed: {event.title}")
    services.log_activity(db, "DOCDB", f"Metadata indexed for {event.title} ({len(payload.tags)} tags)")
    db.commit()
    return _out_all(request, db, [event])[0]


@router.get("/events", response_model=list[schemas.EventOut])
def list_events(
    request: Request,
    q: str | None = Query(None, max_length=100),
    tag: str | None = Query(None, max_length=30),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    stmt = select(models.Event).where(models.Event.visibility == "public")
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(models.Event.title.ilike(like) | models.Event.location.ilike(like))
    events = list(db.scalars(stmt.order_by(models.Event.date, models.Event.id).limit(limit)))
    out = _out_all(request, db, events)
    if tag:
        out = [e for e in out if tag.lower() in (t.lower() for t in e.tags)]
    return out


@router.get("/events/trending", response_model=list[schemas.EventOut])
def trending(request: Request, limit: int = Query(6, ge=1, le=20), db: Session = Depends(get_db)):
    events = list(db.scalars(select(models.Event).where(models.Event.visibility == "public")))
    out = _out_all(request, db, events)
    out.sort(key=lambda e: (e.trending_score, e.attendees, -e.id), reverse=True)
    return out[:limit]


@router.get("/events/{event_id}", response_model=schemas.EventOut)
def get_event(event_id: int, request: Request, db: Session = Depends(get_db)):
    event = db.get(models.Event, event_id)
    if not event:
        raise HTTPException(404, "Event not found")
    return _out_all(request, db, [event])[0]


@router.post("/events/{event_id}/join", response_model=schemas.JoinResult)
def join_event(event_id: int, payload: schemas.JoinRequest, request: Request, db: Session = Depends(get_db)):
    event = db.get(models.Event, event_id)
    user = db.get(models.User, payload.user_id)
    if not event:
        raise HTTPException(404, "Event not found")
    if not user:
        raise HTTPException(404, "User not found")

    existing = db.scalar(
        select(models.Attendance).where(
            models.Attendance.user_id == user.id, models.Attendance.event_id == event.id
        )
    )
    already = existing is not None
    if not already:
        count = db.scalar(
            select(func.count()).select_from(models.Attendance).where(models.Attendance.event_id == event.id)
        )
        if event.capacity is not None and count >= event.capacity:
            raise HTTPException(409, "This event is full")
        db.add(models.Attendance(user_id=user.id, event_id=event.id))
        try:
            db.flush()
        except IntegrityError:  # concurrent duplicate join
            db.rollback()
            already = True
    if not already:
        request.app.state.graph.connect(user.id, event.id)
        request.app.state.cache.incr(event.id)
        services.log_activity(db, "NEO4J", f"{user.name} connected to {event.title}")
        services.log_activity(db, "REDIS", f"Trending signal raised for {event.title}")
        db.commit()
    return schemas.JoinResult(event=_out_all(request, db, [event])[0], already_joined=already)


@router.get("/stats", response_model=schemas.Stats)
def stats(request: Request, db: Session = Depends(get_db)):
    s = request.app.state
    docs = services.all_docs(db)
    activity = db.scalars(select(models.Activity).order_by(models.Activity.id.desc()).limit(30))
    return schemas.Stats(
        users=db.scalar(select(func.count()).select_from(models.User)),
        events=db.scalar(select(func.count()).select_from(models.Event)),
        connections=db.scalar(select(func.count()).select_from(models.Attendance)),
        tags=len({t.lower() for d in docs.values() for t in d.get("tags", [])}),
        backends={"relational": db.bind.dialect.name, "cache": s.cache.kind,
                  "graph": s.graph.kind, "documents": "sql-json"},
        activity=[schemas.Activity(id=a.id, source=a.source, message=a.message, created_at=a.created_at)
                  for a in activity],
    )


def seed_demo(app: FastAPI) -> None:
    with app.state.session_factory() as db:
        if db.scalar(select(func.count()).select_from(models.Event)):
            return
        today = date.today()
        for title, location, days, tags, description in DEMO_EVENTS:
            ev = models.Event(title=title, location=location, date=today + timedelta(days=days))
            db.add(ev)
            db.flush()
            services.put_doc(db, ev.id, description, tags)
        db.commit()


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        Base.metadata.create_all(app.state.engine)
        if settings.seed_demo_data:
            seed_demo(app)
        yield

    app = FastAPI(title="Event Circle Finder API", version="2.0.0", lifespan=lifespan)
    app.state.engine = make_engine(settings.resolved_database_url())
    app.state.session_factory = make_session_factory(app.state.engine)
    app.state.cache = TrendingCache(settings.redis_url)
    app.state.graph = GraphMirror(settings.neo4j_uri, settings.neo4j_username, settings.neo4j_password)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
    app.add_middleware(RateLimitMiddleware, limit=settings.rate_limit_per_minute)
    app.include_router(router)
    return app


app = create_app()
