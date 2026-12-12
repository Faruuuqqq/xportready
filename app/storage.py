"""Storage adapter. SQLite remains a zero-configuration local fallback."""
import json
import os
import sqlite3
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parents[1]


def backend_name():
    return "postgresql" if os.getenv("DATABASE_URL") else "sqlite"


@lru_cache(maxsize=4)
def engine_for(url):
    if not url.startswith("postgresql+psycopg://"):
        raise ValueError("DATABASE_URL must use postgresql+psycopg://")
    return create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=5)


def engine():
    return engine_for(os.environ["DATABASE_URL"])


@contextmanager
def sqlite():
    path = os.getenv("EXPORTREADY_DB", str(ROOT / "data/exportready.db"))
    with sqlite3.connect(path) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
        yield connection


def get_project(pid):
    if backend_name() == "postgresql":
        with engine().connect() as conn:
            return conn.execute(text("SELECT payload FROM projects WHERE id=:id"), {"id": pid}).scalar_one_or_none()
    with sqlite() as conn:
        row = conn.execute("SELECT payload FROM projects WHERE id=?", (pid,)).fetchone()
        return json.loads(row["payload"]) if row else None


def list_projects():
    if backend_name() == "postgresql":
        with engine().connect() as conn:
            return list(conn.execute(text("SELECT payload FROM projects ORDER BY created_at DESC, id DESC")).scalars())
    with sqlite() as conn:
        return [json.loads(row["payload"]) for row in conn.execute("SELECT payload FROM projects ORDER BY rowid DESC")]


def save_project(project):
    payload = json.dumps(project, ensure_ascii=False, allow_nan=False)
    if backend_name() == "postgresql":
        with engine().begin() as conn:
            conn.execute(text("""
                INSERT INTO projects(id,payload) VALUES (:id, CAST(:payload AS jsonb))
                ON CONFLICT(id) DO UPDATE SET payload=excluded.payload
            """), {"id": project["id"], "payload": payload})
    else:
        with sqlite() as conn:
            conn.execute("INSERT INTO projects VALUES (?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload", (project["id"], payload))
