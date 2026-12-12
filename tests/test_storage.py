import os
import uuid
import pytest
from sqlalchemy import text
from app import storage


def test_sqlite_adapter(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("EXPORTREADY_DB", str(tmp_path/"test.db"))
    p = {"id":"sample","name":"first"}
    storage.save_project(p)
    assert storage.get_project("sample") == p
    storage.save_project({"id":"sample","name":"updated"})
    assert storage.list_projects() == [{"id":"sample","name":"updated"}]
    assert storage.get_project("missing") is None


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="Requires migrated PostgreSQL")
def test_postgres_adapter(monkeypatch):
    monkeypatch.setenv("DATABASE_URL",os.environ["TEST_DATABASE_URL"])
    pid = uuid.uuid4().hex
    try:
        p = {"id":pid,"name":"first"}
        storage.save_project(p)
        assert storage.get_project(pid) == p
        p["name"] = "updated"
        storage.save_project(p)
        assert storage.get_project(pid) == p
        assert p in storage.list_projects()
        with storage.engine().connect() as conn:
            assert conn.execute(text("SELECT extversion FROM pg_extension WHERE extname='vector'")).scalar_one()
    finally:
        with storage.engine().begin() as conn:
            conn.execute(text("DELETE FROM projects WHERE id=:id"),{"id":pid})
