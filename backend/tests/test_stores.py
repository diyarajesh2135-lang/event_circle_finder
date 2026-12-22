"""Integration tests for the optional stores. They run only when a server is available:
   TEST_REDIS_URL=redis://localhost:6379/15   TEST_MONGODB_URI=mongodb://localhost:27017
"""
import os

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from conftest import make_settings

REDIS = os.getenv("TEST_REDIS_URL", "")
MONGO = os.getenv("TEST_MONGODB_URI", "")


@pytest.mark.skipif(not REDIS, reason="TEST_REDIS_URL not set")
def test_redis_trending_backend(tmp_path):
    import redis

    redis.Redis.from_url(REDIS).delete("trending:events")
    with TestClient(create_app(make_settings(tmp_path, redis_url=REDIS))) as c:
        assert c.get("/api/health").json()["cache"] == "redis"
        h = {}
        for n in (1, 2):
            r = c.post("/api/auth/register", json={"name": f"U{n}", "email": f"r{n}@x.com", "password": "password123"})
            h[n] = {"Authorization": f"Bearer {r.json()['token']}"}
        ev = c.post("/api/events", json={"title": "R", "location": "L", "date": "2030-01-01", "approval_required": False}, headers=h[1]).json()
        c.post(f"/api/events/{ev['id']}/request", json={"guests": 1}, headers=h[2])
        assert c.get(f"/api/events/{ev['id']}").json()["trending_score"] == 2
        assert redis.Redis.from_url(REDIS).zscore("trending:events", str(ev["id"])) == 2
    redis.Redis.from_url(REDIS).delete("trending:events")


@pytest.mark.skipif(not MONGO, reason="TEST_MONGODB_URI not set")
def test_mongodb_document_backend(tmp_path):
    from pymongo import MongoClient

    db_name = "eventcircle_test"
    MongoClient(MONGO).drop_database(db_name)
    with TestClient(create_app(make_settings(tmp_path, mongodb_uri=MONGO, mongodb_db=db_name))) as c:
        assert c.get("/api/health").json()["documents"] == "mongodb"
        r = c.post("/api/auth/register", json={"name": "M", "email": "m@x.com", "password": "password123"})
        h = {"Authorization": f"Bearer {r.json()['token']}"}
        ev = c.post("/api/events", json={"title": "Doc", "location": "L", "date": "2030-01-01",
                                         "description": "stored in mongo", "tags": ["A", "B"]}, headers=h).json()
        assert ev["description"] == "stored in mongo" and ev["tags"] == ["A", "B"]
        stored = MongoClient(MONGO)[db_name]["event_docs"].find_one({"event_id": ev["id"]})
        assert stored["tags"] == ["A", "B"]
        assert c.get("/api/stats").json()["tags"] == 2
    MongoClient(MONGO).drop_database(db_name)


def test_unreachable_stores_fall_back(tmp_path):
    s = make_settings(tmp_path, redis_url="redis://127.0.0.1:1", mongodb_uri="mongodb://127.0.0.1:1/?serverSelectionTimeoutMS=300")
    with TestClient(create_app(s)) as c:
        h = c.get("/api/health").json()
        assert (h["cache"], h["documents"]) == ("memory", "sql-json")
        roles = {b["role"]: b for b in c.get("/api/stats").json()["backends"]}
        assert roles["cache"]["configured"] and roles["cache"]["fallback"]


def test_mongodb_adapter_with_mongomock(tmp_path, monkeypatch):
    """Exercises MongoDocuments against an in-memory stand-in for the driver (not a real server)."""
    import mongomock
    import pymongo

    monkeypatch.setattr(pymongo, "MongoClient", mongomock.MongoClient)
    with TestClient(create_app(make_settings(tmp_path, mongodb_uri="mongodb://mock", mongodb_db="t"))) as c:
        assert c.get("/api/health").json()["documents"] == "mongodb"
        r = c.post("/api/auth/register", json={"name": "M", "email": "m@x.com", "password": "password123"})
        h = {"Authorization": f"Bearer {r.json()['token']}"}
        ev = c.post("/api/events", json={"title": "Doc", "location": "L", "date": "2030-01-01",
                                         "description": "in mongo", "tags": ["A", "B"]}, headers=h).json()
        assert (ev["description"], ev["tags"]) == ("in mongo", ["A", "B"])
        assert c.get("/api/events?tag=b").json()[0]["id"] == ev["id"]
        assert c.get("/api/stats").json()["tags"] == 2
        # the relational DB holds no copy of the document
        assert not c.app.state.session_factory().execute(__import__("sqlalchemy").text("select count(*) from event_docs")).scalar()
