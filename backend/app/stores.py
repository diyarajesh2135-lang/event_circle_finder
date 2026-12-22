"""The non-relational stores. Each role has a real adapter and a local fallback.

role        primary            fallback (when not configured / unreachable)
----------  -----------------  -------------------------------------------
documents   MongoDB           JSON table in the relational database
cache       Redis              in-process counters
graph       Neo4j              SQL query over the attendance table

The relational database (PostgreSQL / SQLite) is always the source of truth for
users, events and attendance. Redis / Neo4j / MongoDB hold derived or
schema-less data, so losing them never loses an RSVP.
"""
import logging
import threading

from sqlalchemy import func, select

from . import models

log = logging.getLogger("eventcircle")


class TrendingCache:
    """Event popularity as a counter: Redis sorted set, else in-memory."""

    KEY = "trending:events"
    holds = "Trending signal per event"

    def __init__(self, redis_url: str = ""):
        self._lock = threading.Lock()
        self._mem: dict[int, int] = {}
        self._redis = None
        self.kind = "memory"
        self.configured = bool(redis_url)
        if redis_url:
            try:
                import redis

                client = redis.Redis.from_url(redis_url, decode_responses=True, socket_connect_timeout=2)
                client.ping()
                self._redis = client
                self.kind = "redis"
            except Exception as exc:
                log.warning("Redis unavailable (%s); using in-memory counters", exc)

    def incr(self, event_id: int, by: int = 1) -> int:
        if self._redis:
            return int(self._redis.zincrby(self.KEY, by, str(event_id)))
        with self._lock:
            self._mem[event_id] = self._mem.get(event_id, 0) + by
            return self._mem[event_id]

    def remove(self, event_id: int) -> None:
        if self._redis:
            self._redis.zrem(self.KEY, str(event_id))
        else:
            with self._lock:
                self._mem.pop(event_id, None)

    def scores(self) -> dict[int, int]:
        if self._redis:
            return {int(k): int(v) for k, v in self._redis.zrange(self.KEY, 0, -1, withscores=True)}
        with self._lock:
            return dict(self._mem)


class SqlDocuments:
    """Fallback document store: a JSON table in the relational database."""

    kind = "sql-json"
    holds = "Event description and tags"
    configured = False

    def __init__(self, session_factory):
        self._sf = session_factory

    def put(self, event_id: int, description: str, tags: list[str]) -> None:
        with self._sf() as db:
            doc = db.get(models.EventDoc, event_id)
            if doc:
                doc.description, doc.tags = description, tags
            else:
                db.add(models.EventDoc(event_id=event_id, description=description, tags=tags))
            db.commit()

    def delete(self, event_id: int) -> None:
        with self._sf() as db:
            doc = db.get(models.EventDoc, event_id)
            if doc:
                db.delete(doc)
                db.commit()

    def get_many(self, ids: list[int]) -> dict[int, dict]:
        if not ids:
            return {}
        with self._sf() as db:
            rows = db.scalars(select(models.EventDoc).where(models.EventDoc.event_id.in_(ids)))
            return {d.event_id: {"description": d.description, "tags": d.tags or []} for d in rows}

    def distinct_tags(self) -> int:
        with self._sf() as db:
            return len({t.lower() for d in db.scalars(select(models.EventDoc)) for t in (d.tags or [])})


class MongoDocuments:
    """Schema-less event metadata in MongoDB."""

    kind = "mongodb"
    holds = "Event description and tags"
    configured = True

    def __init__(self, uri: str, db_name: str):
        from pymongo import MongoClient

        client = MongoClient(uri, serverSelectionTimeoutMS=3000)
        client.admin.command("ping")
        self._col = client[db_name]["event_docs"]
        self._col.create_index("event_id", unique=True)

    def put(self, event_id: int, description: str, tags: list[str]) -> None:
        self._col.update_one(
            {"event_id": event_id},
            {"$set": {"description": description, "tags": tags}},
            upsert=True,
        )

    def delete(self, event_id: int) -> None:
        self._col.delete_one({"event_id": event_id})

    def get_many(self, ids: list[int]) -> dict[int, dict]:
        if not ids:
            return {}
        return {
            d["event_id"]: {"description": d.get("description", ""), "tags": d.get("tags", [])}
            for d in self._col.find({"event_id": {"$in": ids}})
        }

    def distinct_tags(self) -> int:
        return len({t.lower() for t in self._col.distinct("tags")})


def make_documents(mongodb_uri: str, mongodb_db: str, session_factory):
    if mongodb_uri:
        try:
            return MongoDocuments(mongodb_uri, mongodb_db)
        except Exception as exc:
            log.warning("MongoDB unavailable (%s); using SQL JSON table", exc)
    docs = SqlDocuments(session_factory)
    docs.configured = bool(mongodb_uri)
    return docs


class GraphMirror:
    """Neo4j mirror of (User)-[:GOING_TO]->(Event) used for recommendations."""

    holds = "Who is going to what (recommendation graph)"

    def __init__(self, uri: str, username: str, password: str):
        self._driver = None
        self.kind = "sql"
        self.configured = bool(uri)
        if uri:
            try:
                from neo4j import GraphDatabase

                driver = GraphDatabase.driver(uri, auth=(username, password))
                driver.verify_connectivity()
                self._driver = driver
                self.kind = "neo4j"
            except Exception as exc:
                log.warning("Neo4j unavailable (%s); using SQL recommendations", exc)

    @property
    def enabled(self) -> bool:
        return self._driver is not None

    def _run(self, query: str, **params):
        try:
            with self._driver.session() as s:
                return list(s.run(query, **params))
        except Exception as exc:
            log.warning("Neo4j call failed: %s", exc)
            return None

    def connect(self, user_id: int, event_id: int) -> None:
        if self._driver:
            self._run(
                "MERGE (u:User {id:$u}) MERGE (e:Event {id:$e}) MERGE (u)-[:GOING_TO]->(e)",
                u=user_id, e=event_id,
            )

    def disconnect(self, user_id: int, event_id: int) -> None:
        if self._driver:
            self._run("MATCH (:User {id:$u})-[r:GOING_TO]->(:Event {id:$e}) DELETE r", u=user_id, e=event_id)

    def remove_event(self, event_id: int) -> None:
        if self._driver:
            self._run("MATCH (e:Event {id:$e}) DETACH DELETE e", e=event_id)

    def sync(self, pairs: list[tuple[int, int]]) -> None:
        """Idempotently load existing approved attendance (e.g. when Neo4j is enabled later)."""
        if self._driver and pairs:
            self._run(
                "UNWIND $p AS x MERGE (u:User {id:x[0]}) MERGE (e:Event {id:x[1]}) MERGE (u)-[:GOING_TO]->(e)",
                p=[list(p) for p in pairs],
            )

    def recommend(self, user_id: int, limit: int) -> list[tuple[int, int]] | None:
        """(event_id, number of shared-attendance peers going), or None if Neo4j is off/failing."""
        if not self._driver:
            return None
        rows = self._run(
            """
            MATCH (me:User {id:$u})-[:GOING_TO]->(:Event)<-[:GOING_TO]-(peer:User)
            WHERE peer <> me
            MATCH (peer)-[:GOING_TO]->(rec:Event)
            WHERE NOT (me)-[:GOING_TO]->(rec)
            RETURN rec.id AS id, count(DISTINCT peer) AS peers
            ORDER BY peers DESC, id LIMIT $limit
            """,
            u=user_id, limit=limit,
        )
        return None if rows is None else [(r["id"], r["peers"]) for r in rows]


def seat_counts(db, event_ids: list[int] | None = None) -> dict[int, int]:
    """Approved seats per event (each approval is the member plus their guests)."""
    stmt = select(models.Attendance.event_id, func.coalesce(func.sum(1 + models.Attendance.guests), 0)).where(
        models.Attendance.status == models.APPROVED
    )
    if event_ids is not None:
        stmt = stmt.where(models.Attendance.event_id.in_(event_ids))
    return {eid: int(n) for eid, n in db.execute(stmt.group_by(models.Attendance.event_id)).all()}

