# Event Circle Finder

[![CI](https://github.com/diyarajesh2135-lang/event_circle_finder/actions/workflows/ci.yml/badge.svg)](https://github.com/diyarajesh2135-lang/event_circle_finder/actions/workflows/ci.yml)

A full-stack app for discovering community events, RSVP'ing in one click, and getting recommendations from people who attend the same events as you. It is also a compact demonstration of **polyglot persistence**: relational data, schema-less documents, a trending cache and a graph each live in the store that suits them, and every optional store degrades gracefully to a local fallback.

**Live demo:** <https://event-circle-finder.vercel.app/> · API docs: <https://event-circle-api.onrender.com/docs>

> Demo on free tiers: the API sleeps when idle, so the first load can take up to a minute. There is no authentication; please don't enter real personal data.

## Problem

Event discovery is noisy and open ticketing attracts people who never show up. EventCircle models *hotspots*: events whose hosts curate the guest list, with +1s, capacity limits and invites, and it recommends events through shared attendance.

## Features

- Accounts: register / sign in, scrypt-hashed passwords, revocable bearer sessions
- Host a hotspot: capacity, +1 limit, public or private, open-join or approve-each-guest
- Guests request an invite (with +1s) or join instantly on open events; hosts approve / decline, or invite members by email; invitees accept or decline; anyone can cancel
- Capacity counts members and their guests; guest list is visible to the host and approved guests only
- Trending ranking and blended recommendations: people who go to your events (graph) + shared tags + your stated interest, upcoming public events only
- Hosts can edit or delete their events
- Search, profile with invites / plans / recommendations, mobile-friendly layout
- Intelligence Hub: live counts, which data store is serving each role, and a real activity log

## Polyglot persistence

Each kind of data lives in the store that suits it. Every non-relational store is optional and falls back automatically, so the app always runs and an outage never loses an RSVP.

| Role | Holds | Primary | Fallback |
| --- | --- | --- | --- |
| Relational (source of truth) | users, sessions, events, attendance, activity | PostgreSQL (`DATABASE_URL`) | SQLite |
| Documents | event description + tags (schema-less) | MongoDB (`MONGODB_URI`) | JSON table in the relational DB |
| Cache | trending signal per event (sorted set) | Redis (`REDIS_URL`) | in-process counters |
| Graph | who is going to what; recommendation traversal | Neo4j (`NEO4J_*`) | SQL query on attendance |

Schema changes are managed with Alembic migrations (`backend/migrations`), applied automatically at start-up; databases created before migrations existed are stamped and upgraded in place.

## Tech stack

React 19 · Vite · Tailwind CSS 3 · Framer Motion · FastAPI · Pydantic v2 · SQLAlchemy 2 · Alembic · PostgreSQL / SQLite · MongoDB · Redis · Neo4j · pytest · ESLint

## Architecture

```
React SPA ──/api (Bearer token)──▶ FastAPI
                                    ├─ SQLAlchemy + Alembic ─▶ PostgreSQL | SQLite   (source of truth)
                                    ├─ documents ────────────▶ MongoDB    | SQL JSON table
                                    ├─ cache ────────────────▶ Redis      | memory
                                    └─ graph ────────────────▶ Neo4j      | SQL query
```

Approved attendance is written to the relational DB first, then mirrored to Redis (trending) and Neo4j (graph). If Neo4j is enabled later, existing approvals are synced at start-up.

## Folder structure

```
backend/
  app/            config, db, models, schemas, auth, stores, services, routes_*, main
  migrations/     Alembic revisions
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

Backend (`backend/.env`, see `.env.example`): `DATABASE_URL`, `DATA_DIR`, `REDIS_URL`, `MONGODB_URI`, `MONGODB_DB`, `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD`, `CORS_ORIGINS`, `SESSION_DAYS`, `RATE_LIMIT_PER_MINUTE`, `AUTH_RATE_LIMIT_PER_MINUTE`, `SEED_DEMO_DATA`. All optional.
Frontend (`frontend/.env`): `VITE_API_URL` – only when the API is on another origin.

## API overview

Interactive docs at `/docs`. Endpoints marked 🔒 need `Authorization: Bearer <token>`.

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/auth/register`, `/api/auth/login` | returns `{token, user}` (409 duplicate email, 401 bad credentials) |
| POST | `/api/auth/logout` 🔒 | revoke the session |
| GET | `/api/auth/me` 🔒 | current user |
| POST | `/api/events` 🔒 | create a hotspot (you become the host) |
| GET | `/api/events?q=&tag=&limit=` | list public events (`my_status` filled in when signed in) |
| GET | `/api/events/trending?limit=` | ranked by trending signal |
| GET | `/api/events/{id}` | event detail |
| PATCH / DELETE | `/api/events/{id}` 🔒 host | edit (partial) / delete the event |
| POST | `/api/events/{id}/request` 🔒 | `{guests}`: request an invite, or join instantly if open; 409 when full |
| POST | `/api/events/{id}/respond` 🔒 | `{accept, guests}`: answer a host invite |
| POST | `/api/events/{id}/cancel` 🔒 | cancel / withdraw |
| POST | `/api/events/{id}/invite` 🔒 host | `{email}`: invite a member |
| GET | `/api/events/{id}/requests` 🔒 host | requests and invites |
| POST | `/api/events/{id}/requests/{rid}/decision` 🔒 host | `{decision: approve\|decline}` |
| GET | `/api/events/{id}/guests` 🔒 | approved guests (host and guests only) |
| GET | `/api/me/events` 🔒 | my plans, invites and hosted events |
| GET | `/api/me/recommendations` 🔒 | events people who share your events are going to |
| GET | `/api/stats`, `/api/health` | counts, data-store status, activity log |

## Deployment (free tier)

1. **Database:** create a free Postgres (e.g. Neon) and copy its connection string.
2. **API on Render:** New → Blueprint → select this repo (`render.yaml`). Set `DATABASE_URL` and `CORS_ORIGINS` (your Vercel URL, no trailing slash).
3. **Frontend on Vercel:** import the repo, set *Root Directory* to `frontend`, and add `VITE_API_URL` = your Render URL (no trailing slash).

Free Render instances sleep when idle. This is a demo: anyone can register and create data, so don't enter real personal information. POSTs are rate-limited per IP (per process), and auth endpoints more strictly. Set `REDIS_URL`, `MONGODB_URI` and `NEO4J_*` on Render (free tiers: Upstash, MongoDB Atlas, Neo4j Aura) to switch those stores on.

## Testing

```powershell
cd backend;  .\.venv\Scripts\python -m pytest
cd frontend; npm run lint; npm test; npm run build
```

Redis and MongoDB integration tests run when `TEST_REDIS_URL` / `TEST_MONGODB_URI` are set; otherwise they are skipped. The MongoDB adapter is also tested against an in-memory driver stand-in (`mongomock`).

## Known limitations / future improvements

- Neo4j adapter is implemented but untested against a live server; MongoDB is tested only against `mongomock`. Redis is tested against a real server.
- Rate limiting is per process and in memory (use Redis for multi-instance).
- No password reset, email verification or payments; invites are matched to existing members by email (no outgoing email).
- No image uploads, chat or real-time updates; frontend tests cover the API client only (no component or browser tests).
