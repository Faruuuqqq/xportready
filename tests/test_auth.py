import os
import uuid
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from app.main import app
from app import storage


def test_local_mode_session(monkeypatch):
    monkeypatch.delenv("XPORTREADY_AUTH",raising=False)
    with TestClient(app) as client:
        assert client.get("/api/auth/session").json()=={"enabled":False,"authenticated":False}


def test_auth_fails_closed_without_postgres(monkeypatch):
    monkeypatch.setenv("XPORTREADY_AUTH","required")
    monkeypatch.delenv("DATABASE_URL",raising=False)
    with TestClient(app) as client:
        assert client.get("/api/projects").status_code==503


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"),reason="Requires dedicated migrated PostgreSQL test database")
def test_account_isolation_and_revocation(monkeypatch):
    monkeypatch.setenv("DATABASE_URL",os.environ["TEST_DATABASE_URL"])
    monkeypatch.setenv("XPORTREADY_AUTH","required")
    monkeypatch.setenv("XPORTREADY_ORIGIN","http://testserver")
    monkeypatch.setenv("XPORTREADY_COOKIE_SECURE","false")
    emails=[uuid.uuid4().hex+"@example.test" for _ in range(2)]
    password="synthetic-test-password"
    project={"name":"private","weight_kg":500}
    try:
        with TestClient(app,headers={"Origin":"http://testserver"}) as a, TestClient(app,headers={"Origin":"http://testserver"}) as b:
            assert a.get("/api/projects").status_code==401
            for client,email in zip((a,b),emails):
                r=client.post("/api/auth/register",json={"email":email,"password":password})
                assert r.status_code==201
                assert "HttpOnly" in r.headers["set-cookie"]
                assert client.get("/api/auth/session").json()["authenticated"]
            created=a.post("/api/projects",json=project)
            assert created.status_code==201
            pid=created.json()["id"]
            assert a.get("/api/projects/"+pid).status_code==200
            assert b.get("/api/projects").json()==[]
            for path in (f"/api/projects/{pid}",f"/api/projects/{pid}/report"):
                assert b.get(path).status_code==404
            assert b.patch(f"/api/projects/{pid}/requirements/invoice",json={"status":"documented"}).status_code==404
            assert a.post("/api/projects",json=project,headers={"Origin":"https://foreign.example"}).status_code==403
            token=a.cookies.get("xportready_session")
            assert a.post("/api/auth/logout",json={}).status_code==200
            a.cookies.set("xportready_session",token)
            assert a.get("/api/projects").status_code==401
            a.cookies.clear()
            assert a.post("/api/auth/login",json={"email":emails[0],"password":"wrong-password-test"}).status_code==401
            assert a.post("/api/auth/login",json={"email":emails[0],"password":password}).status_code==200
            assert a.get("/api/projects/"+pid).status_code==200
            monkeypatch.setenv("XPORTREADY_AUTH","local")
            assert all(p["id"]!=pid for p in a.get("/api/projects").json())
    finally:
        with storage.engine().begin() as conn:
            for email in emails:
                conn.execute(text("DELETE FROM projects WHERE owner_id IN (SELECT id FROM accounts WHERE email=:email)"),{"email":email})
                conn.execute(text("DELETE FROM accounts WHERE email=:email"),{"email":email})
