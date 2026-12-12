"""Storage adapter. SQLite remains a zero-configuration local fallback."""
import json
import os
import sqlite3
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache
from pathlib import Path

from sqlalchemy import create_engine, text
from fastapi import HTTPException

ROOT = Path(__file__).resolve().parents[1]
current_owner = ContextVar("current_owner", default=None)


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


def project_scope(alias="projects",write=False):
    if alias not in {"projects","p"}:raise ValueError("Invalid project alias")
    roles=" AND m.role IN ('owner','admin','editor')" if write else ""
    return f"""(({alias}.organization_id IS NULL AND {alias}.owner_id IS NOT DISTINCT FROM CAST(:owner AS text))
        OR ({alias}.organization_id IS NOT NULL AND EXISTS(
        SELECT 1 FROM organization_members m WHERE m.organization_id={alias}.organization_id
        AND m.user_id=CAST(:owner AS text){roles})))"""

def audit(conn,oid,action,target_id,details=None):
    if oid is not None:
        conn.execute(text("""
            INSERT INTO organization_audit(organization_id,actor_id,action,target_id,details)
            VALUES(:oid,:actor,:action,:target,CAST(:details AS jsonb))
        """),{"oid":oid,"actor":current_owner.get(),"action":action,"target":str(target_id),
              "details":json.dumps(details or {},ensure_ascii=False,allow_nan=False)})

def audit_project(conn,pid,action,details=None):
    oid=conn.execute(text("SELECT organization_id FROM projects WHERE id=:pid"),{"pid":pid}).scalar_one()
    audit(conn,oid,action,pid,details)

def get_project(pid,write=False):
    if backend_name() == "postgresql":
        with engine().connect() as conn:
            return conn.execute(text("SELECT payload FROM projects WHERE id=:id AND "+project_scope(write=write)), {"id": pid, "owner": current_owner.get()}).scalar_one_or_none()
    with sqlite() as conn:
        row = conn.execute("SELECT payload FROM projects WHERE id=?", (pid,)).fetchone()
        return json.loads(row["payload"]) if row else None


def list_projects():
    if backend_name() == "postgresql":
        with engine().connect() as conn:
            return list(conn.execute(text("SELECT payload FROM projects WHERE "+project_scope()+" ORDER BY created_at DESC, id DESC"), {"owner":current_owner.get()}).scalars())
    with sqlite() as conn:
        return [json.loads(row["payload"]) for row in conn.execute("SELECT payload FROM projects ORDER BY rowid DESC")]


def save_project(project,organization_id=None):
    if organization_id is not None and backend_name()!='postgresql':raise HTTPException(503,'Organization requires PostgreSQL')
    payload = json.dumps(project, ensure_ascii=False, allow_nan=False)
    if backend_name() == "postgresql":
        with engine().begin() as conn:
            if organization_id is not None:
                role=conn.execute(text("SELECT role FROM organization_members WHERE organization_id=:oid AND user_id=:uid FOR SHARE"),
                    {"oid":organization_id,"uid":current_owner.get()}).scalar_one_or_none()
                if role not in {"owner","admin","editor"}:raise HTTPException(404,"Organization not found or not writable")
            result=conn.execute(text("""
                INSERT INTO projects(id,payload,owner_id,organization_id) VALUES(:id,CAST(:payload AS jsonb),:owner,:oid)
                ON CONFLICT(id) DO UPDATE SET payload=excluded.payload
                WHERE projects.organization_id IS NULL AND excluded.organization_id IS NULL
                  AND projects.owner_id IS NOT DISTINCT FROM excluded.owner_id
            """),{"id":project["id"],"payload":payload,"owner":current_owner.get(),"oid":organization_id})
            if result.rowcount==1:audit(conn,organization_id,"project.created",project["id"])
            if result.rowcount != 1:
                raise PermissionError("Project ownership mismatch")
    else:
        with sqlite() as conn:
            conn.execute("INSERT INTO projects VALUES (?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload", (project["id"], payload))


def mutate_project(pid, change, action='project.updated'):
    """Serialize read/modify/write updates, including concurrent document application."""
    if backend_name() == "postgresql":
        with engine().begin() as conn:
            p=conn.execute(text("SELECT payload FROM projects WHERE id=:id AND "+project_scope(write=True)+" FOR UPDATE"),{"id":pid,"owner":current_owner.get()}).scalar_one_or_none()
            if p is None:
                return None
            change(p)
            conn.execute(text("UPDATE projects SET payload=CAST(:payload AS jsonb) WHERE id=:id"),
                         {"id":pid,"payload":json.dumps(p,ensure_ascii=False,allow_nan=False)})
            audit_project(conn,pid,action)
            return p
    with sqlite() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row=conn.execute("SELECT payload FROM projects WHERE id=?",(pid,)).fetchone()
        if row is None:
            return None
        p=json.loads(row["payload"])
        change(p)
        conn.execute("UPDATE projects SET payload=? WHERE id=?",(json.dumps(p,ensure_ascii=False,allow_nan=False),pid))
        return p
