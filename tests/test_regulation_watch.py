import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from app.main import app,SOURCES
from app import regulation_watch as watch,storage

def test_normalization_and_allowlist():
    assert watch.normalize_html("<html><head><title>x</title></head><body>Hello <script>evil</script> world</body></html>")=="Hello world"
    assert watch.allowed_url(SOURCES[0]["url"],SOURCES)
    assert not watch.allowed_url("https://www.customs.go.jp/other",SOURCES)
    assert not watch.allowed_url("http://localhost/",SOURCES)
    assert watch.change_excerpt("old rule","new rule")[0]["after"]=="new"

@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"),reason="Requires migrated PostgreSQL")
def test_observation_history_and_api(monkeypatch):
    monkeypatch.setenv("DATABASE_URL",os.environ["TEST_DATABASE_URL"])
    monkeypatch.setenv("XPORTREADY_AUTH","local")
    url=SOURCES[0]["url"]
    pid=None
    with storage.engine().begin() as conn:
        conn.execute(text("DELETE FROM regulation_observations WHERE source_url=:url"),{"url":url})
    try:
        assert watch.record(url,"Synthetic first snapshot",SOURCES)=="baseline"
        assert watch.record(url,"Synthetic first snapshot",SOURCES)=="unchanged"
        assert watch.record(url,"Synthetic second snapshot",SOURCES)=="changed"
        with TestClient(app) as client:
            pid=client.post("/api/projects",json={"name":"Watch demo","weight_kg":500}).json()["id"]
            result=client.get(f"/api/projects/{pid}/regulation-watch").json()
            item=next(s for s in result["sources"] if s["url"]==url)
            assert item["status"]=="change_detected"
            assert item["diff"] and item["source_ids"]==[SOURCES[0]["id"]]
            assert client.get("/api/projects/missing/regulation-watch").status_code==404
        assert SOURCES[0]["review_status"]=="curated_unverified_effectivity"
    finally:
        with storage.engine().begin() as conn:
            conn.execute(text("DELETE FROM regulation_observations WHERE source_url=:url"),{"url":url})
            if pid:conn.execute(text("DELETE FROM projects WHERE id=:id"),{"id":pid})
