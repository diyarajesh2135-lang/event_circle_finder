import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def make_settings(tmp_path, **kw):
    base = dict(
        data_dir=tmp_path, database_url=f"sqlite:///{(tmp_path / 't.db').as_posix()}",
        redis_url="", mongodb_uri="", neo4j_uri="", seed_demo_data=False,
        rate_limit_per_minute=0, auth_rate_limit_per_minute=0,
    )
    base.update(kw)
    return Settings(**base)


@pytest.fixture()
def client(tmp_path):
    with TestClient(create_app(make_settings(tmp_path))) as c:
        yield c


class Api:
    """Tiny helper: register users and call the API as them."""

    def __init__(self, client):
        self.c = client
        self.n = 0

    def user(self, name=None):
        self.n += 1
        name = name or f"User{self.n}"
        r = self.c.post("/api/auth/register", json={
            "name": name, "email": f"u{self.n}@example.com", "password": "password123", "interest": "AI"})
        assert r.status_code == 201, r.text
        body = r.json()
        return {"id": body["user"]["id"], "h": {"Authorization": f"Bearer {body['token']}"}, "email": f"u{self.n}@example.com"}

    def event(self, host, title="Ev", **kw):
        body = {"title": title, "location": "Pune", "date": "2030-01-01", "description": "d",
                "tags": ["AI", "ai", " Data "], **kw}
        r = self.c.post("/api/events", json=body, headers=host["h"])
        assert r.status_code == 201, r.text
        return r.json()

    def request(self, user, event, guests=0):
        return self.c.post(f"/api/events/{event['id']}/request", json={"guests": guests}, headers=user["h"])


@pytest.fixture()
def api(client):
    return Api(client)
