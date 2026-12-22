"""Pluggable stores: trending cache, document store, optional graph mirror.

Redis and Neo4j are optional. When they are not configured (or unreachable) the
app keeps working: counters live in memory and recommendations are computed from
the relational attendance table.
"""
import logging
import threading
from pathlib import Path

from tinydb import Query, TinyDB

log = logging.getLogger("eventcircle")


class TrendingCache:
    KEY = "trending:events"

    def __init__(self, redis_url: str = ""):
        self._lock = threading.Lock()
        self._mem: dict[int, int] = {}
        self._redis = None
        self.kind = "memory"
        if redis_url:
            try:
                import redis

                client = redis.Redis.from_url(redis_url, decode_responses=True, socket_connect_timeout=2)
                client.ping()
                self._redis = client
                self.kind = "redis"
            except Exception as exc:  # pragma: no cover - needs a Redis server
                log.warning("Redis unavailable (%s); using in-memory counters", exc)

    def incr(self, event_id: int) -> int:
        if self._redis:
            return int(self._redis.zincrby(self.KEY, 1, str(event_id)))
        with self._lock:
            self._mem[event_id] = self._mem.get(event_id, 0) + 1
            return self._mem[event_id]

    def scores(self) -> dict[int, int]:
        if self._redis:
            return {int(k): int(v) for k, v in self._redis.zrange(self.KEY, 0, -1, withscores=True)}
        with self._lock:
            return dict(self._mem)


class DocumentStore:
    """Schema-less event metadata (description, tags) in TinyDB."""

    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = TinyDB(path)
        self._lock = threading.Lock()
        self.kind = "tinydb"

    def put(self, event_id: int, description: str, tags: list[str]) -> None:
        q = Query()
        with self._lock:
            self._db.upsert(
                {"event_id": event_id, "description": description, "tags": tags}, q.event_id == event_id
            )

    def all(self) -> dict[int, dict]:
        with self._lock:
            return {d["event_id"]: d for d in self._db.all()}


class GraphMirror:
    """Optional Neo4j mirror of User-[:INTERESTED_IN]->Event."""

    def __init__(self, uri: str, username: str, password: str):
        self._driver = None
        self.kind = "sql"
        if uri:
            try:
                from neo4j import GraphDatabase

                driver = GraphDatabase.driver(uri, auth=(username, password))
                driver.verify_connectivity()
                self._driver = driver
                self.kind = "neo4j"
            except Exception as exc:  # pragma: no cover - needs a Neo4j server
                log.warning("Neo4j unavailable (%s); using SQL recommendations", exc)

    @property
    def enabled(self) -> bool:
        return self._driver is not None

    def connect(self, user_id: int, event_id: int) -> None:
        if not self._driver:
            return
        try:  # pragma: no cover - needs a Neo4j server
            with self._driver.session() as s:
                s.run(
                    "MERGE (u:User {id:$u}) MERGE (e:Event {id:$e}) MERGE (u)-[:INTERESTED_IN]->(e)",
                    u=user_id,
                    e=event_id,
                )
        except Exception as exc:  # pragma: no cover
            log.warning("Neo4j write failed: %s", exc)

    def recommend(self, user_id: int, limit: int) -> list[int] | None:
        if not self._driver:
            return None
        try:  # pragma: no cover - needs a Neo4j server
            with self._driver.session() as s:
                rows = s.run(
                    """
                    MATCH (me:User {id:$u})-[:INTERESTED_IN]->(:Event)<-[:INTERESTED_IN]-(peer:User)
                    WHERE peer <> me
                    MATCH (peer)-[:INTERESTED_IN]->(rec:Event)
                    WHERE NOT (me)-[:INTERESTED_IN]->(rec)
                    RETURN rec.id AS id, count(DISTINCT peer) AS peers
                    ORDER BY peers DESC LIMIT $limit
                    """,
                    u=user_id,
                    limit=limit,
                )
                return [r["id"] for r in rows]
        except Exception as exc:  # pragma: no cover
            log.warning("Neo4j read failed: %s", exc)
            return None
