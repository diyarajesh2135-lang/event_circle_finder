import sqlite3

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.main import create_app
from app.migrate import upgrade
from conftest import make_settings


# ---------- auth ----------
def test_register_login_me_logout(client):
    r = client.post("/api/auth/register", json={"name": "Ann", "email": "Ann@Example.com", "password": "password123"})
    assert r.status_code == 201 and "password" not in r.text and "hash" not in r.text
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    assert client.get("/api/auth/me", headers=h).json()["email"] == "ann@example.com"
    login = client.post("/api/auth/login", json={"email": "ANN@example.com", "password": "password123"})
    assert login.status_code == 200
    assert client.post("/api/auth/logout", headers=h).status_code == 204
    assert client.get("/api/auth/me", headers=h).status_code == 401  # revoked


def test_auth_validation_and_errors(client):
    bad = lambda **kw: client.post("/api/auth/register", json={"name": "A", "email": "a@x.com", "password": "password123", **kw})  # noqa: E731
    assert bad(email="nope").status_code == 422
    assert bad(password="short").status_code == 422
    assert bad(name="  ").status_code == 422
    assert bad().status_code == 201
    assert bad().status_code == 409
    assert client.post("/api/auth/login", json={"email": "a@x.com", "password": "wrongpass1"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "no@x.com", "password": "password123"}).status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer junk"}).status_code == 401
    assert client.get("/api/auth/me").status_code == 401


def test_auth_rate_limit(tmp_path):
    s = make_settings(tmp_path, auth_rate_limit_per_minute=3)
    with TestClient(create_app(s)) as c:
        codes = [c.post("/api/auth/login", json={"email": "a@x.com", "password": "x"}).status_code for _ in range(5)]
        assert codes == [401, 401, 401, 429, 429]
        assert c.get("/api/health").status_code == 200


# ---------- events ----------
def test_create_event_requires_login_and_validates(client, api):
    body = {"title": "T", "location": "L", "date": "2030-01-01"}
    assert client.post("/api/events", json=body).status_code == 401
    host = api.user()
    assert client.post("/api/events", json={**body, "title": " "}, headers=host["h"]).status_code == 422
    assert client.post("/api/events", json={**body, "date": "nope"}, headers=host["h"]).status_code == 422
    assert client.post("/api/events", json={**body, "plus_ones_max": 9}, headers=host["h"]).status_code == 422
    ev = api.event(host)
    assert ev["tags"] == ["AI", "Data"] and ev["is_host"] and ev["host_name"] == "User1"


def test_listing_search_and_privacy(client, api):
    host = api.user()
    api.event(host, "Alpha")
    api.event(host, "Hidden", visibility="private")
    assert [e["title"] for e in client.get("/api/events").json()] == ["Alpha"]
    assert [e["title"] for e in client.get("/api/events?q=alp").json()] == ["Alpha"]
    assert client.get("/api/events?tag=data").json()[0]["title"] == "Alpha"
    assert client.get("/api/events?q=zzz").json() == []
    assert client.get("/api/events/999").status_code == 404


def test_open_event_rsvp_is_instant_and_idempotent(client, api):
    host, guest = api.user(), api.user()
    ev = api.event(host, approval_required=False)
    out = api.request(guest, ev, guests=1).json()
    assert out["my_status"] == "approved" and out["attendees"] == 2 and out["trending_score"] == 2
    again = api.request(guest, ev, guests=1).json()
    assert again["attendees"] == 2 and again["trending_score"] == 2


def test_approval_flow(client, api):
    host, guest, other = api.user(), api.user(), api.user()
    ev = api.event(host, approval_required=True)
    assert api.request(guest, ev).json()["my_status"] == "requested"
    assert client.get(f"/api/events/{ev['id']}", headers=guest["h"]).json()["attendees"] == 0
    reqs = client.get(f"/api/events/{ev['id']}/requests", headers=host["h"]).json()
    assert [r["status"] for r in reqs] == ["requested"]
    # only the host can see/decide
    assert client.get(f"/api/events/{ev['id']}/requests", headers=other["h"]).status_code == 403
    dec = f"/api/events/{ev['id']}/requests/{reqs[0]['id']}/decision"
    assert client.post(dec, json={"decision": "approve"}, headers=other["h"]).status_code == 403
    assert client.post(dec, json={"decision": "approve"}, headers=host["h"]).json()["status"] == "approved"
    assert client.post(dec, json={"decision": "approve"}, headers=host["h"]).status_code == 409
    assert client.get(f"/api/events/{ev['id']}", headers=guest["h"]).json()["my_status"] == "approved"


def test_decline_blocks_rerequest(client, api):
    host, guest = api.user(), api.user()
    ev = api.event(host)
    api.request(guest, ev)
    rid = client.get(f"/api/events/{ev['id']}/requests", headers=host["h"]).json()[0]["id"]
    client.post(f"/api/events/{ev['id']}/requests/{rid}/decision", json={"decision": "decline"}, headers=host["h"])
    assert api.request(guest, ev).status_code == 403


def test_capacity_counts_guests(client, api):
    host, a, b = api.user(), api.user(), api.user()
    ev = api.event(host, approval_required=False, capacity=3, plus_ones_max=2)
    assert api.request(a, ev, guests=1).status_code == 200  # 2 seats
    assert api.request(b, ev, guests=1).status_code == 409  # would need 2 more, 1 left
    assert api.request(b, ev, guests=0).status_code == 200
    assert api.request(a, ev, guests=3).status_code == 422  # over plus_ones_max


def test_host_cannot_request_own_event(client, api):
    host = api.user()
    assert api.request(host, api.event(host)).status_code == 400


def test_invite_accept_and_decline(client, api):
    host, g1, g2 = api.user(), api.user(), api.user()
    ev = api.event(host)
    inv = lambda u: client.post(f"/api/events/{ev['id']}/invite", json={"email": u["email"]}, headers=host["h"])  # noqa: E731
    assert inv(g1).status_code == 201 and inv(g2).status_code == 201
    assert client.post(f"/api/events/{ev['id']}/invite", json={"email": "ghost@x.com"}, headers=host["h"]).status_code == 404
    assert client.post(f"/api/events/{ev['id']}/invite", json={"email": g1["email"]}, headers=g2["h"]).status_code == 403
    mine = client.get("/api/me/events", headers=g1["h"]).json()
    assert mine[0]["my_status"] == "invited"
    acc = client.post(f"/api/events/{ev['id']}/respond", json={"accept": True, "guests": 1}, headers=g1["h"]).json()
    assert acc["my_status"] == "approved" and acc["attendees"] == 2
    dec = client.post(f"/api/events/{ev['id']}/respond", json={"accept": False}, headers=g2["h"]).json()
    assert dec["my_status"] == "declined"
    assert client.post(f"/api/events/{ev['id']}/respond", json={"accept": True}, headers=g2["h"]).status_code == 409


def test_cancel_frees_seats(client, api):
    host, g = api.user(), api.user()
    ev = api.event(host, approval_required=False, capacity=1)
    api.request(g, ev)
    out = client.post(f"/api/events/{ev['id']}/cancel", headers=g["h"]).json()
    assert out["my_status"] == "cancelled" and out["attendees"] == 0
    assert api.request(g, ev).json()["my_status"] == "approved"  # can rejoin


def test_guest_list_visibility(client, api):
    host, going, outsider = api.user(), api.user(), api.user()
    ev = api.event(host, approval_required=False)
    api.request(going, ev)
    url = f"/api/events/{ev['id']}/guests"
    assert [g["name"] for g in client.get(url, headers=going["h"]).json()] == [going and "User2"]
    assert len(client.get(url, headers=host["h"]).json()) == 1
    assert client.get(url, headers=outsider["h"]).status_code == 403
    assert client.get(url).status_code == 401


def test_trending_and_recommendations(client, api):
    host = api.user()
    a, b, c = (api.event(host, t, approval_required=False, tags=[t]) for t in ("A", "B", "C"))
    me, peer, stranger, fan = (api.user() for _ in range(4))
    for u, e in [(me, a), (peer, a), (peer, b), (stranger, c), (stranger, b), (fan, b)]:
        api.request(u, e)
    assert [e["title"] for e in client.get("/api/events/trending").json()][0] == "B"
    recs = client.get("/api/me/recommendations", headers=me["h"]).json()
    assert [e["title"] for e in recs] == ["B"]  # peer is also going to B; C has no shared people
    assert client.get("/api/me/recommendations").status_code == 401


def test_recommendations_use_tags_and_interest(client, api):
    host = api.user()
    api.event(host, "Run Club", approval_required=False, tags=["running"], date="2030-03-01")
    api.event(host, "Trail Run", approval_required=False, tags=["running", "outdoors"], date="2030-03-02")
    api.event(host, "Poker Night", approval_required=False, tags=["poker"], date="2030-03-03")
    api.event(host, "Old Run", approval_required=False, tags=["running"], date="2001-01-01")
    me = api.user()  # interest = "AI" from the helper -> no match by interest
    run_club = next(e for e in client.get("/api/events").json() if e["title"] == "Run Club")
    api.request(me, run_club)
    titles = [e["title"] for e in client.get("/api/me/recommendations", headers=me["h"]).json()]
    assert titles[0] in ("Run Club", "Trail Run")
    assert "Poker Night" not in titles and "Old Run" not in titles  # unrelated / past
    # a brand-new member with a matching interest gets tag/title matches
    r = client.post("/api/auth/register", json={"name": "Runner", "email": "run@x.com", "password": "password123", "interest": "poker"})
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    assert [e["title"] for e in client.get("/api/me/recommendations", headers=h).json()] == ["Poker Night"]


def test_host_can_edit_and_delete(client, api):
    host, guest, other = api.user(), api.user(), api.user()
    ev = api.event(host, "Old Name", approval_required=False, capacity=2)
    api.request(guest, ev, guests=1)
    url = f"/api/events/{ev['id']}"
    assert client.patch(url, json={"title": "X"}, headers=other["h"]).status_code == 403
    assert client.patch(url, json={"title": "X"}).status_code == 401
    assert client.patch(url, json={"capacity": 1}, headers=host["h"]).status_code == 409  # 2 seats taken
    out = client.patch(url, json={"title": "New Name", "description": "fresh", "tags": ["z"], "capacity": 5}, headers=host["h"]).json()
    assert (out["title"], out["description"], out["tags"], out["capacity"], out["attendees"]) == ("New Name", "fresh", ["z"], 5, 2)
    assert client.patch(url, json={"title": " "}, headers=host["h"]).status_code == 422
    assert client.delete(url, headers=other["h"]).status_code == 403
    assert client.delete(url, headers=host["h"]).status_code == 204
    assert client.get(url).status_code == 404
    assert client.get("/api/me/events", headers=guest["h"]).json() == []
    assert client.get("/api/stats").json()["connections"] == 0


def test_stats(client, api):
    host, g = api.user(), api.user()
    ev = api.event(host, approval_required=False)
    api.request(g, ev)
    s = client.get("/api/stats").json()
    assert (s["users"], s["events"], s["connections"], s["tags"]) == (2, 1, 1, 2)
    roles = {b["role"]: b for b in s["backends"]}
    assert roles["cache"]["store"] == "memory" and roles["cache"]["fallback"]
    assert roles["relational"]["store"] == "sqlite" and s["activity"]


def test_demo_seed(tmp_path):
    with TestClient(create_app(make_settings(tmp_path, seed_demo_data=True))) as c:
        events = c.get("/api/events").json()
        assert len(events) == 3 and not events[0]["approval_required"] and events[0]["tags"]
        assert c.get("/api/stats").json()["users"] == 0  # the system host is not a member


# ---------- migrations ----------
def test_upgrade_from_pre_migration_database(tmp_path):
    """A DB created by the first release (no alembic table) upgrades in place, keeping its data."""
    path = tmp_path / "old.db"
    con = sqlite3.connect(path)
    con.executescript("""
    CREATE TABLE users (id INTEGER PRIMARY KEY, name VARCHAR(120) NOT NULL, email VARCHAR(254) NOT NULL,
      interest VARCHAR(120) NOT NULL, profession VARCHAR(120) NOT NULL, created_at DATETIME NOT NULL);
    CREATE UNIQUE INDEX ix_users_email ON users (email);
    CREATE TABLE events (id INTEGER PRIMARY KEY, title VARCHAR(160) NOT NULL, location VARCHAR(160) NOT NULL,
      date DATE NOT NULL, visibility VARCHAR(20) NOT NULL, capacity INTEGER, organizer_id INTEGER,
      created_at DATETIME NOT NULL);
    CREATE TABLE attendances (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, event_id INTEGER NOT NULL,
      created_at DATETIME NOT NULL, UNIQUE (user_id, event_id));
    CREATE TABLE activity (id INTEGER PRIMARY KEY, source VARCHAR(20) NOT NULL, message VARCHAR(300) NOT NULL,
      created_at DATETIME NOT NULL);
    CREATE TABLE event_docs (event_id INTEGER PRIMARY KEY, description TEXT NOT NULL, tags JSON NOT NULL);
    INSERT INTO users VALUES (1,'Old','old@x.com','AI','','2026-01-01 00:00:00');
    INSERT INTO events VALUES (1,'Legacy','Pune','2030-01-01','public',NULL,NULL,'2026-01-01 00:00:00');
    INSERT INTO attendances VALUES (1,1,1,'2026-01-01 00:00:00');
    """)
    con.commit(); con.close()
    engine = create_engine(f"sqlite:///{path.as_posix()}")
    upgrade(engine)
    upgrade(engine)  # idempotent
    with engine.connect() as c:
        assert c.execute(text("select status, guests from attendances")).one() == ("approved", 0)
        assert c.execute(text("select approval_required, plus_ones_max from events")).one() == (0, 2)
        assert c.execute(text("select version_num from alembic_version")).scalar() == "0002"
        assert c.execute(text("select count(*) from sessions")).scalar() == 0
