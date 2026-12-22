"""Environment-driven configuration. No secrets live in source control."""
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def normalize_db_url(url: str) -> str:
    """Make any Postgres URL use the installed psycopg2 driver."""
    for prefix in ("postgresql+psycopg://", "postgresql://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql+psycopg2://" + url[len(prefix):]
    return url


def _csv(value: str) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()]


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


@dataclass(frozen=True)
class Settings:
    data_dir: Path = field(default_factory=lambda: Path(_env("DATA_DIR", "./data")))
    database_url: str = ""
    cors_origins: list[str] = field(
        default_factory=lambda: _csv(_env("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"))
    )
    redis_url: str = field(default_factory=lambda: _env("REDIS_URL"))
    mongodb_uri: str = field(default_factory=lambda: _env("MONGODB_URI"))
    mongodb_db: str = field(default_factory=lambda: _env("MONGODB_DB", "eventcircle"))
    neo4j_uri: str = field(default_factory=lambda: _env("NEO4J_URI"))
    neo4j_username: str = field(default_factory=lambda: _env("NEO4J_USERNAME"))
    neo4j_password: str = field(default_factory=lambda: _env("NEO4J_PASSWORD"))
    rate_limit_per_minute: int = field(default_factory=lambda: int(_env("RATE_LIMIT_PER_MINUTE", "60")))
    auth_rate_limit_per_minute: int = field(default_factory=lambda: int(_env("AUTH_RATE_LIMIT_PER_MINUTE", "10")))
    session_days: int = field(default_factory=lambda: int(_env("SESSION_DAYS", "30")))
    seed_demo_data: bool = field(default_factory=lambda: _env("SEED_DEMO_DATA", "1") == "1")

    def resolved_database_url(self) -> str:
        if self.database_url:
            return normalize_db_url(self.database_url)
        env_url = _env("DATABASE_URL")
        if env_url:
            return normalize_db_url(env_url)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{(self.data_dir / 'events.db').as_posix()}"
