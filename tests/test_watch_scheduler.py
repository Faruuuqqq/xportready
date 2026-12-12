import os
import pytest
from sqlalchemy import text
from fastapi.testclient import TestClient
from app.main import app,SOURCES
from app import watch_scheduler as scheduler,storage

def test_schedule_opt_in(monkeypatch):
    monkeypatch.delenv("XPORTREADY_WATCH_ENABLED",raising=False)
    monkeypatch.setenv("XPORTREADY_WATCH_SOURCE_IDS","JP-HS-01,JP-HS-01,ID-PEB-01")
    assert scheduler.schedule_entries()=={}
    assert scheduler.check_source("JP-HS-01",SOURCES)=="disabled"
    monkeypatch.setenv("XPORTREADY_WATCH_ENABLED","true")
    assert len(scheduler.schedule_entries())==2
    assert scheduler.check_source("JP-FOOD-01",SOURCES)=="disabled"

@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"),reason="Requires migrated PostgreSQL")
def test_checks_and_project_reviews(monkeypatch):
    monkeypatch.setenv("DATABASE_URL",os.environ["TEST_DATABASE_URL"])
    monkeypatch.setenv("XPORTREADY_AUTH","local")
    monkeypatch.setenv("XPORTREADY_WATCH_ENABLED","true")
    monkeypatch.setenv("XPORTREADY_WATCH_SOURCE_IDS","JP-HS-01")
    url=SOURCES[0]["url"]
    ids=[]
    try:
        assert scheduler.check_source("JP-HS-01",SOURCES,fetcher=lambda *_:"Baseline example")=="baseline"
        assert scheduler.check_source("JP-HS-01",SOURCES,fetcher=lambda *_:pytest.fail("duplicate fetch"))=="already_checked"
        assert scheduler.check_source("JP-HS-01",SOURCES,"manual",lambda *_:"Changed example")=="changed"
        def fail(*args):raise TimeoutError("synthetic")
        assert scheduler.check_source("JP-HS-01",SOURCES,"manual",fail)=="failed"
        with TestClient(app) as client:
            def create():
                pid=client.post("/api/projects",json={"name":"watch","weight_kg":5}).json()["id"]
                ids.append(pid)
                return "/api/projects/"+pid+"/regulation-watch"
            a,b=create(),create()
            def item(path):return next(s for s in client.get(path).json()["sources"] if s["url"]==url)
            value=item(a)
            assert value["last_check"]["outcome"]=="failed"
            assert value["status"]=="change_detected"
            oid=value["observation_id"]
            assert client.post(f"{a}/{oid}/review",json={"note":"Read source"}).status_code==200
            assert item(a)["review"]["note"]=="Read source"
            assert item(b)["review"] is None
            assert client.post(f"{a}/{oid}/review",json={"note":"Duplicate"}).status_code==409
            assert scheduler.check_source("JP-HS-01",SOURCES,"manual",lambda *_:"Another change")=="changed"
            assert item(a)["review"] is None
            history=item(a)["snapshot_history"]
            assert len(history)==3 and history[1]["review_note"]=="Read source"
            assert item(b)["snapshot_history"][1]["review_note"] is None
            assert [c["outcome"] for c in item(a)["check_history"]]==["changed","failed","changed","baseline"]
            assert client.post(f"{b}/{oid}/review",json={"note":"Stale"}).status_code==409
    finally:
        with storage.engine().begin() as conn:
            for pid in ids:conn.execute(text("DELETE FROM projects WHERE id=:pid"),{"pid":pid})
            conn.execute(text("DELETE FROM regulation_checks WHERE source_url=:url"),{"url":url})
            conn.execute(text("DELETE FROM regulation_observations WHERE source_url=:url"),{"url":url})


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"),reason="Requires migrated PostgreSQL")
def test_review_cross_account(monkeypatch):
    import uuid
    monkeypatch.setenv("DATABASE_URL",os.environ["TEST_DATABASE_URL"])
    monkeypatch.setenv("XPORTREADY_AUTH","required")
    monkeypatch.setenv("XPORTREADY_ORIGIN","http://testserver")
    monkeypatch.setenv("XPORTREADY_COOKIE_SECURE","false")
    url=SOURCES[0]["url"]
    emails=[uuid.uuid4().hex+"@example.test" for _ in range(2)]
    try:
        scheduler.check_source("JP-HS-01",SOURCES,"manual",lambda *_:"first")
        scheduler.check_source("JP-HS-01",SOURCES,"manual",lambda *_:"second")
        with TestClient(app,headers={"Origin":"http://testserver"}) as a, TestClient(app,headers={"Origin":"http://testserver"}) as b:
            for c,email in zip((a,b),emails):
                assert c.post("/api/auth/register",json={"email":email,"password":"synthetic-password"}).status_code==201
            p=a.post("/api/projects",json={"name":"private","weight_kg":5}).json()
            path=f"/api/projects/{p['id']}/regulation-watch"
            item=next(s for s in a.get(path).json()["sources"] if s["url"]==url)
            assert b.get(path).status_code==404
            review=path+"/"+str(item["observation_id"])+"/review"
            assert b.post(review,json={"note":"unauthorized"}).status_code==404
            assert a.post(review,json={"note":"Read source"}).status_code==200
    finally:
        with storage.engine().begin() as conn:
            for email in emails:
                conn.execute(text("DELETE FROM projects WHERE owner_id IN (SELECT id FROM accounts WHERE email=:email)"),{"email":email})
                conn.execute(text("DELETE FROM accounts WHERE email=:email"),{"email":email})
            conn.execute(text("DELETE FROM regulation_checks WHERE source_url=:url"),{"url":url})
            conn.execute(text("DELETE FROM regulation_observations WHERE source_url=:url"),{"url":url})
