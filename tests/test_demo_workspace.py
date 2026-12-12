import os
import uuid
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from app.main import app
from app import storage

def test_local_demo_seed_and_isolation_from_existing(tmp_path,monkeypatch):
    monkeypatch.setenv("XPORTREADY_AUTH","local")
    monkeypatch.delenv("DATABASE_URL",raising=False)
    monkeypatch.setenv("EXPORTREADY_DB",str(tmp_path/"demo.db"))
    with TestClient(app) as c:
        existing=c.post("/api/projects",json={"name":"Existing","weight_kg":22}).json()
        r=c.post("/api/projects/demo",json={})
        assert r.status_code==201,r.text
        p=r.json()
        assert p["demo"] is True and p["id"]!=existing["id"]
        assert p["hs_code"]=="0901.11" and p["weight_kg"]==500
        report=c.get("/api/projects/"+p["id"]+"/report").json()
        assert report["progress"]==14
        assert any(f["severity"]=="mismatch" and f["field"]=="net_weight_kg" for f in report["findings"])
        assert p["documents"]["invoice"]["fields"]["net_weight_kg"]=="500"
        assert p["documents"]["packing"]["fields"]["net_weight_kg"]=="480"
        assert c.get("/api/projects/"+existing["id"]).json()==existing
        sample=c.get("/api/projects/"+p["id"]+"/demo-files/packing")
        assert sample.status_code==200 and "480 kg" in sample.text and "SYNTHETIC DEMO" in sample.text
        assert c.get("/api/projects/"+existing["id"]+"/demo-files/invoice").status_code==404
        fresh=c.post("/api/projects/demo",json={}).json()
        assert fresh["id"]!=p["id"] and c.get("/api/projects/"+p["id"]).json()==p

@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"),reason="Requires migrated PostgreSQL")
def test_authenticated_demo_is_personal(tmp_path,monkeypatch):
    monkeypatch.setenv("DATABASE_URL",os.environ["TEST_DATABASE_URL"])
    monkeypatch.setenv("XPORTREADY_AUTH","required")
    monkeypatch.setenv("XPORTREADY_ALLOW_REGISTRATION","true")
    monkeypatch.setenv("XPORTREADY_ORIGIN","http://testserver")
    monkeypatch.setenv("XPORTREADY_COOKIE_SECURE","false")
    emails=[uuid.uuid4().hex+"@example.test" for _ in range(2)]
    try:
        with TestClient(app,headers={"Origin":"http://testserver"}) as a,TestClient(app,headers={"Origin":"http://testserver"}) as b:
            assert a.post("/api/projects/demo",json={}).status_code==401
            for c,email in zip((a,b),emails):
                assert c.post("/api/auth/register",json={"email":email,"password":"synthetic-password"}).status_code==201
            r=a.post("/api/projects/demo",json={})
            assert r.status_code==201,r.text
            p=r.json()
            path="/api/projects/"+p["id"]
            assert "organization_id" not in p
            assert b.get(path+"/report").status_code==404
            assert b.get(path+"/demo-files/invoice").status_code==404
            assert a.get(path+"/demo-files/invoice").status_code==200
            assert a.post(path+"/assessments").status_code==201
    finally:
        with storage.engine().begin() as conn:
            for email in emails:
                conn.execute(text("DELETE FROM assessment_runs WHERE project_id IN (SELECT id FROM projects WHERE owner_id IN (SELECT id FROM accounts WHERE email=:email))"),{"email":email})
                conn.execute(text("DELETE FROM projects WHERE owner_id IN (SELECT id FROM accounts WHERE email=:email)"),{"email":email})
                conn.execute(text("DELETE FROM accounts WHERE email=:email"),{"email":email})
