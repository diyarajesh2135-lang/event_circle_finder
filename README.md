# Event Circle Finder

A full-stack app for discovering community events, RSVP'ing in one click, and getting recommendations from people who attend the same events as you. It is also a compact demonstration of **polyglot persistence**: relational data, schema-less documents, a trending cache and a graph each live in the store that suits them, and every optional store degrades gracefully to a local fallback.

**Live demo:** <https://event-circle-finder.vercel.app/> · API docs: <https://event-circle-api.onrender.com/docs>

> Demo on free tiers: the API sleeps when idle, so the first load can take up to a minute. There is no authentication; please don't enter real personal data.

## Problem

Event discovery is noisy. Ranking by what people actually RSVP to (trending) and suggesting events through shared attendance (graph-style recommendations) surfaces relevant circles faster than a flat list.

## Features

- Sign up (email-unique), persistent session in the browser
- Host events with title, place, date, description, tags, capacity and public/private visibility
- Search (title/city), trending ranking, event detail with one-click RSVP (idempotent, capacity-aware)
- Profile with *your events* and *recommended for you* (events joined by people who share an event with you)
- Intelligence Hub: real counts, which backends are active, and an activity log written by the API
- Responsive layout (sidebar on desktop, bottom nav on mobile), loading / error / empty states

## Tech stack

| Layer | Tech |
| --- | --- |
| Frontend | React 19, Vite, Tailwind CSS 3, Framer Motion, lucide-react |
| Backend | FastAPI, Pydantic v2, SQLAlchemy 2 |
| Relational | SQLite by default, PostgreSQL via `DATABASE_URL` |
| Documents | JSON document table (event description + tags) |
| Trending cache | In-memory by default, Redis via `REDIS_URL` |
| Graph | SQL query by default, Neo4j mirror/queries via `NEO4J_*` |
| Tests | pytest + FastAPI TestClient; ESLint |

## Architecture

```
React SPA ──/api──▶ FastAPI (app/main.py)
                      ├─ SQLAlchemy ─▶ users, events, attendances, event_docs (JSON), activity  (SQLite | Postgres)
                      ├─ TrendingCache ─▶ memory | Redis sorted set
                      └─ GraphMirror ───▶ Neo4j (optional) – otherwise SQL recommendations
```

The relational `attendances` table is the source of truth. Redis and Neo4j are optional accelerators: if they are not configured or unreachable at start-up the API logs a warning and uses the fallback.

## Folder structure

```
backend/
  app/            config, db, models, schemas, stores, services, main (routes)
  tests/          API tests
  requirements*.txt, .env.example
frontend/
  src/components  views and ui primitives
  src/context     session state
  src/utils       API client, hooks
```

## Getting started

Requirements: Python 3.11+, Node 20+.

```powershell
# backend
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
copy .env.example .env        # optional; defaults work
.\.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000

# frontend (second terminal)
cd frontend
npm install
npm run dev                   # http://localhost:5173 (proxies /api to :8000)
```

On first start with an empty database, three demo events are seeded (`SEED_DEMO_DATA=0` disables this). Interactive API docs: <http://localhost:8000/docs>.

## Environment variables

Backend (`backend/.env`, see `.env.example`): `DATABASE_URL`, `DATA_DIR`, `CORS_ORIGINS`, `RATE_LIMIT_PER_MINUTE`, `REDIS_URL`, `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD`, `SEED_DEMO_DATA`. All optional.
Frontend (`frontend/.env`): `VITE_API_URL` – only when the API is on another origin.

## API overview

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | liveness + active cache/graph backends |
| POST | `/api/users` | create user (409 on duplicate email) |
| GET | `/api/users/{id}` | fetch user |
| GET | `/api/users/{id}/events` | events the user joined |
| GET | `/api/users/{id}/recommendations` | events joined by shared-attendance peers |
| POST | `/api/events` | create event |
| GET | `/api/events?q=&tag=&limit=` | list public events |
| GET | `/api/events/trending?limit=` | ranked by RSVP signal |
| GET | `/api/events/{id}` | fetch event |
| POST | `/api/events/{id}/join` | RSVP `{user_id}`; idempotent; 409 when full |
| GET | `/api/stats` | counts, active backends, recent activity |

## Deployment (free tier)

1. **Database:** create a free Postgres (e.g. Neon) and copy its connection string.
2. **API on Render:** New → Blueprint → select this repo (`render.yaml`). Set `DATABASE_URL` and `CORS_ORIGINS` (your Vercel URL, no trailing slash).
3. **Frontend on Vercel:** import the repo, set *Root Directory* to `frontend`, and add `VITE_API_URL` = your Render URL (no trailing slash).

Free Render instances sleep when idle. This is a demo deployment without authentication: anyone can create data. POSTs are rate-limited per IP (per process).

## Testing

```powershell
cd backend;  .\.venv\Scripts\python -m pytest   # 11 tests
cd frontend; npm run lint; npm run build
```

## Known limitations / future improvements

- **No authentication.** Users are identified by an id kept in `localStorage`; anyone can act as any user id. Next step: password/OAuth login with signed sessions and authorization on `join` / `events`.
- Rate limiting is per process and in memory.
- Redis and Neo4j code paths are implemented but have not been exercised against live servers in this repository's tests.
- No schema migrations yet (tables are created with `create_all`); add Alembic before changing models in production.
- No rate limiting, event editing/deletion, or image uploads; no frontend test suite.
