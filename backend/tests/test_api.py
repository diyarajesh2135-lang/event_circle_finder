from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


@pytest.fixture()
def client(tmp_path):
    settings = Settings(
        data_dir=tmp_path, database_url=f"sqlite:///{(tmp_path / 't.db').as_posix()}",
        redis_url="", neo4j_uri="", seed_demo_data=False,
    )
    with TestClient(create_app(settings)) as c:
        yield c


def mk_user(client, n):
    r = client.post("/api/users", json={"name": f"U{n}", "email": f"u{n}@example.com", "interest": "AI"})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def mk_event(client, title="Ev", **kw):
    body = {"title": title, "location": "Pune", "date": str(date.today() + timedelta(days=3)),
            "description": "desc", "tags": ["AI", "ai", " Data "], **kw}
    r = client.post("/api/events", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"


def test_user_validation_and_duplicate(client):
    assert client.post("/api/users", json={"name": "A", "email": "bad", "interest": ""}).status_code == 422
    mk_user(client, 1)
    dup = client.post("/api/users", json={"name": "B", "email": "U1@example.com"})
    assert dup.status_code == 409


def test_event_create_dedupes_tags_and_lists(client):
    ev = mk_event(client, "Alpha")
    assert ev["tags"] == ["AI", "Data"] and ev["attendees"] == 0
    assert [e["title"] for e in client.get("/api/events?q=alp").json()] == ["Alpha"]
    assert client.get("/api/events?tag=data").json()[0]["id"] == ev["id"]
    assert client.get("/api/events?q=zzz").json() == []
    assert client.get("/api/events/999").status_code == 404


def test_event_validation(client):
    r = client.post("/api/events", json={"title": " ", "location": "x", "date": "2030-01-01"})
    assert r.status_code == 422
    r = client.post("/api/events", json={"title": "x", "location": "x", "date": "nope"})
    assert r.status_code == 422
    r = client.post("/api/events", json={"title": "x", "location": "x", "date": "2030-01-01", "organizer_id": 42})
    assert r.status_code == 404


def test_join_is_idempotent_and_updates_trending(client):
    uid, ev = mk_user(client, 1), mk_event(client)
    first = client.post(f"/api/events/{ev['id']}/join", json={"user_id": uid}).json()
    assert first["already_joined"] is False and first["event"]["attendees"] == 1
    again = client.post(f"/api/events/{ev['id']}/join", json={"user_id": uid}).json()
    assert again["already_joined"] is True and again["event"]["attendees"] == 1
    assert again["event"]["trending_score"] == 1
    assert client.get("/api/users/%d/events" % uid).json()[0]["id"] == ev["id"]


def test_join_errors_and_capacity(client):
    ev = mk_event(client, capacity=1)
    u1, u2 = mk_user(client, 1), mk_user(client, 2)
    assert client.post(f"/api/events/{ev['id']}/join", json={"user_id": 999}).status_code == 404
    assert client.post("/api/events/999/join", json={"user_id": u1}).status_code == 404
    assert client.post(f"/api/events/{ev['id']}/join", json={"user_id": u1}).status_code == 200
    assert client.post(f"/api/events/{ev['id']}/join", json={"user_id": u2}).status_code == 409


def test_trending_order(client):
    a, b = mk_event(client, "A"), mk_event(client, "B")
    users = [mk_user(client, i) for i in range(3)]
    for u in users:
        client.post(f"/api/events/{b['id']}/join", json={"user_id": u})
    client.post(f"/api/events/{a['id']}/join", json={"user_id": users[0]})
    assert [e["title"] for e in client.get("/api/events/trending").json()] == ["B", "A"]


def test_recommendations_via_shared_attendees(client):
    shared, other, unrelated = mk_event(client, "Shared"), mk_event(client, "Rec"), mk_event(client, "Nope")
    me, peer, stranger = mk_user(client, 1), mk_user(client, 2), mk_user(client, 3)
    for u, e in [(me, shared), (peer, shared), (peer, other), (stranger, unrelated)]:
        client.post(f"/api/events/{e['id']}/join", json={"user_id": u})
    recs = client.get(f"/api/users/{me}/recommendations").json()
    assert [e["title"] for e in recs] == ["Rec"]
    assert client.get("/api/users/999/recommendations").status_code == 404


def test_stats_reflect_real_data(client):
    uid, ev = mk_user(client, 1), mk_event(client)
    client.post(f"/api/events/{ev['id']}/join", json={"user_id": uid})
    s = client.get("/api/stats").json()
    assert (s["users"], s["events"], s["connections"], s["tags"]) == (1, 1, 1, 2)
    assert s["backends"]["cache"] == "memory" and s["activity"]


def test_rate_limit(tmp_path):
    settings = Settings(
        data_dir=tmp_path, database_url=f"sqlite:///{(tmp_path / 'r.db').as_posix()}",
        redis_url="", neo4j_uri="", seed_demo_data=False, rate_limit_per_minute=3,
    )
    with TestClient(create_app(settings)) as c:
        codes = [c.post("/api/users", json={"name": "A", "email": f"a{i}@x.com"}).status_code for i in range(5)]
        assert codes == [201, 201, 201, 429, 429]
        assert c.get("/api/health").status_code == 200


def test_postgres_urls_use_psycopg2():
    from app.config import normalize_db_url

    for u in ("postgres://a@h/db", "postgresql://a@h/db", "postgresql+psycopg://a@h/db"):
        assert normalize_db_url(u) == "postgresql+psycopg2://a@h/db"
    assert normalize_db_url("sqlite:///x.db") == "sqlite:///x.db"
