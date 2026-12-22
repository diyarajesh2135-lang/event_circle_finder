"""Run Alembic migrations programmatically (called at start-up)."""
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

MIGRATIONS = Path(__file__).resolve().parent.parent / "migrations"


def upgrade(engine) -> None:
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS))
    tables = set(inspect(engine).get_table_names())
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        # A database created before migrations existed already has the 0001 schema.
        if "alembic_version" not in tables and "users" in tables:
            command.stamp(cfg, "0001")
        command.upgrade(cfg, "head")
