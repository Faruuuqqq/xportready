import os
import uuid
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from app.main import app,SOURCES,requirements,compare
from app import storage
from app.assessment_graph import run

def demo():
    p={"id":"demo","name":"Demo","origin":"ID","destination":"JP","roast":"green","decaf":False,"dried":"yes","purpose":"business","hs_code":"0901.11","weight_kg":500,"documents":{}}
    p["requirements"]=requirements(p)
    return p

def test_graph_never_grants_clearance():
    p=demo()
    r=run(p,SOURCES,compare(p))
    assert r["workflow_engine"]=="langgraph" and r["critical_gaps"]==7
    assert len(r["trace"])==3 and r["generation_mode"]=="deterministic"
    assert {s["id"] for s in r["evidence"]}=={req["source"] for req in p["requirements"]}
    for req in p["requirements"]:req["status"]="documented"
    r=run(p,SOURCES,compare(p))
    assert r["documentation_progress"]==100
    assert any(g["id"]=="official-review" for g in r["gaps"])
    assert "bukan" in r["notice"]

@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"),reason="Requires migrated PostgreSQL")
def test_review_scope_and_stale(monkeypatch):
    monkeypatch.setenv("DATABASE_URL",os.environ["TEST_DATABASE_URL"])
    monkeypatch.setenv("XPORTREADY_AUTH","required")
    monkeypatch.setenv("XPORTREADY_ORIGIN","http://testserver")
    monkeypatch.setenv("XPORTREADY_COOKIE_SECURE","false")
    emails=[uuid.uuid4().hex+"@example.test" for _ in range(2)]
    try:
        with TestClient(app,headers={"Origin":"http://testserver"}) as a, TestClient(app,headers={"Origin":"http://testserver"}) as b:
            for c,email in zip((a,b),emails):
                assert c.post("/api/auth/register",json={"email":email,"password":"synthetic-password"}).status_code==201
            p=a.post("/api/projects",json={"name":"assessment","weight_kg":500}).json()
            path="/api/projects/"+p["id"]+"/assessments"
            created=a.post(path)
            assert created.status_code==201,created.text
            rid=created.json()["id"]
            review={"decision":"reviewed","note":"Reviewed synthetic example"}
            assert b.get(path).status_code==404
            assert b.post(path+"/"+rid+"/review",json=review).status_code==404
            assert a.patch("/api/projects/"+p["id"]+"/requirements/invoice",json={"status":"documented"}).status_code==200
            assert a.get(path).json()["runs"][0]["stale"]
            assert a.post(path+"/"+rid+"/review",json=review).status_code==409
            fresh=a.post(path).json()
            reviewed=a.post(path+"/"+fresh["id"]+"/review",json=review)
            assert reviewed.status_code==200 and reviewed.json()["state"]=="reviewed"
            assert a.post(path+"/"+fresh["id"]+"/review",json=review).status_code==409
            assert a.post(path+"/"+rid+"/review",json={"decision":"rejected","note":"Stale"}).status_code==200
    finally:
        with storage.engine().begin() as conn:
            for email in emails:
                conn.execute(text("DELETE FROM assessment_runs WHERE project_id IN (SELECT id FROM projects WHERE owner_id IN (SELECT id FROM accounts WHERE email=:e))"),{"e":email})
                conn.execute(text("DELETE FROM projects WHERE owner_id IN (SELECT id FROM accounts WHERE email=:e)"),{"e":email})
                conn.execute(text("DELETE FROM accounts WHERE email=:e"),{"e":email})
