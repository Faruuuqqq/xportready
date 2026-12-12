import os
import uuid
import pytest
from fastapi.testclient import TestClient
from redis.exceptions import ConnectionError
from app.main import app
from app import rate_limit

def test_policy_uses_account_not_forwarded_header():
    assert rate_limit.policy("/api/projects/p/advisor","POST","user","peer")==("ai","user",12,60)
    assert rate_limit.policy("/api/auth/login","POST",None,"peer")==("auth","peer",10,60)

def test_limit_failure_and_headers(monkeypatch,tmp_path):
    monkeypatch.setenv("XPORTREADY_RATE_LIMIT","true")
    monkeypatch.setenv("XPORTREADY_AUTH","local")
    monkeypatch.delenv("DATABASE_URL",raising=False)
    monkeypatch.setenv("EXPORTREADY_DB",str(tmp_path/"db"))
    monkeypatch.setattr(rate_limit,"consume",lambda *a:(False,22))
    with TestClient(app) as client:
        r=client.get("/api/projects",headers={"X-Forwarded-For":"1.2.3.4"})
        assert r.status_code==429 and r.headers["Retry-After"]=="22"
        assert r.headers["X-Content-Type-Options"]=="nosniff"
        assert r.headers["Cache-Control"]=="no-store"
        assert client.post("/api/auth/login",json={}).status_code==429
        def broken(*a):raise ConnectionError("offline")
        monkeypatch.setattr(rate_limit,"consume",broken)
        assert client.get("/api/projects").status_code==503
        assert client.get("/api/health").status_code==200

@pytest.mark.skipif(not os.getenv("TEST_RATE_LIMIT_REDIS"),reason="Requires disposable Redis")
def test_atomic_shared_quota(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    monkeypatch.setenv("XPORTREADY_RATE_LIMIT_REDIS_URL",os.environ["TEST_RATE_LIMIT_REDIS"])
    subject=uuid.uuid4().hex
    with ThreadPoolExecutor(max_workers=16) as pool:
        results=list(pool.map(lambda _:rate_limit.consume("test",subject,10,60),range(40)))
    assert sum(allowed for allowed,_ in results)==10
    assert all(1<=ttl<=60 for _,ttl in results)
    assert rate_limit.consume("test",subject+"-other",10,60)[0]
