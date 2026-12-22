import logging
from contextlib import asynccontextmanager
from datetime import timedelta

from fastapi import FastAPI, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import auth, models, schemas, services
from .config import Settings
from .db import make_engine, make_session_factory
from .migrate import upgrade
from .ratelimit import RateLimitMiddleware
from .routes_auth import router as auth_router
from .routes_events import router as events_router
from .stores import GraphMirror, TrendingCache, make_documents

log = logging.getLogger("eventcircle")

DEMO_HOST = ("EventCircle Team", "team@eventcircle.local")
DEMO_EVENTS = [
    ("AI Builders Circle", "Bangalore", 21, ["AI", "Machine Learning", "Startups"],
     "A meetup for AI founders and developers discussing emerging trends and collaboration."),
    ("Finance Summit", "Mumbai", 35, ["Finance", "Fintech", "Venture Capital"],
     "Investors, analysts and fintech founders networking over the year's biggest themes."),
    ("Anime & Cosplay Meetup", "Chennai", 14, ["Anime", "Cosplay", "Gaming"],
     "Anime and cosplay fans, creators and gamers socialising at themed events."),
]


def seed_demo(app: FastAPI) -> None:
    """Open (no approval) demo events hosted by a login-less system account."""
    today = services.today()
    with app.state.session_factory() as db:
        if db.scalar(select(func.count()).select_from(models.Event)):
            return
        host = models.User(name=DEMO_HOST[0], email=DEMO_HOST[1], password_hash=None)
        db.add(host)
        db.flush()
        created = []
        for title, location, days, tags, description in DEMO_EVENTS:
            ev = models.Event(
                title=title, location=location, date=today + timedelta(days=days),
                organizer_id=host.id, approval_required=False, plus_ones_max=2,
            )
            db.add(ev)
            db.flush()
            created.append((ev.id, description, tags))
        db.commit()
    for event_id, description, tags in created:
        app.state.docs.put(event_id, description, tags)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        upgrade(app.state.engine)
        if settings.seed_demo_data:
            seed_demo(app)
        if app.state.graph.enabled:
            with app.state.session_factory() as db:
                app.state.graph.sync(services.approved_pairs(db))
        yield

    app = FastAPI(title="Event Circle Finder API", version="3.0.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.log = log
    app.state.engine = make_engine(settings.resolved_database_url())
    app.state.session_factory = make_session_factory(app.state.engine)
    app.state.cache = TrendingCache(settings.redis_url)
    app.state.docs = make_documents(settings.mongodb_uri, settings.mongodb_db, app.state.session_factory)
    app.state.graph = GraphMirror(settings.neo4j_uri, settings.neo4j_username, settings.neo4j_password)
    app.add_middleware(
        RateLimitMiddleware, limit=settings.rate_limit_per_minute, auth_limit=settings.auth_rate_limit_per_minute
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "Authorization"],
    )
    app.include_router(auth_router)
    app.include_router(events_router)

    @app.get("/api/health", tags=["meta"])
    def health(request: Request):
        s = request.app.state
        return {"status": "ok", "cache": s.cache.kind, "graph": s.graph.kind, "documents": s.docs.kind}

    @app.get("/api/stats", response_model=schemas.Stats, tags=["meta"])
    def stats(request: Request, db: Session = Depends(auth.get_db)):
        s = request.app.state
        activity = db.scalars(select(models.Activity).order_by(models.Activity.id.desc()).limit(30))
        count = lambda model, *where: db.scalar(select(func.count()).select_from(model).where(*where))  # noqa: E731
        stores = [
            ("relational", "Accounts, events, RSVPs, sessions (source of truth)", db.bind.dialect.name, False, False),
            ("documents", s.docs.holds, s.docs.kind, s.docs.configured, s.docs.kind == "sql-json"),
            ("cache", s.cache.holds, s.cache.kind, s.cache.configured, s.cache.kind == "memory"),
            ("graph", s.graph.holds, s.graph.kind, s.graph.configured, s.graph.kind == "sql"),
        ]
        return schemas.Stats(
            users=count(models.User, models.User.password_hash.is_not(None)),
            events=count(models.Event),
            connections=count(models.Attendance, models.Attendance.status == models.APPROVED),
            tags=s.docs.distinct_tags(),
            backends=[
                schemas.BackendInfo(role=r, holds=h, store=k, configured=c, fallback=f) for r, h, k, c, f in stores
            ],
            activity=[
                schemas.Activity(id=a.id, source=a.source, message=a.message, created_at=a.created_at)
                for a in activity
            ],
        )

    return app


app = create_app()
