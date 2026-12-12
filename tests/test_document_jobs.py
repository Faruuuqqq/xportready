import os
import uuid
import time
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from app import object_store,document_jobs,storage
from app.main import app


def test_local_objects(tmp_path,monkeypatch):
    monkeypatch.setenv("XPORTREADY_OBJECT_STORE","local")
    monkeypatch.setenv("XPORTREADY_OBJECT_DIR",str(tmp_path))
    key="a"*32+"/"+"b"*32
    object_store.put(key,b"synthetic")
    assert object_store.get(key)==b"synthetic"
    with pytest.raises(ValueError):
        object_store.get("../outside")
    object_store.delete(key)
    assert not object_store.local_path(key).exists()


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"),reason="Requires migrated PostgreSQL")
def test_jobs_review_retry_and_conflict(tmp_path,monkeypatch):
    from app.tasks import process_document
    monkeypatch.setenv("DATABASE_URL",os.environ["TEST_DATABASE_URL"])
    monkeypatch.setenv("XPORTREADY_JOBS","true")
    monkeypatch.setenv("XPORTREADY_AUTH","local")
    monkeypatch.setenv("XPORTREADY_OBJECT_STORE","local")
    monkeypatch.setenv("XPORTREADY_OBJECT_DIR",str(tmp_path))
    monkeypatch.setattr(document_jobs,"submit",lambda jid,attempt:None)
    client=TestClient(app)
    pid=client.post("/api/projects",json={"name":"job-demo","weight_kg":500}).json()["id"]
    path=f"/api/projects/{pid}"
    body=b"Exporter: Demo Coffee\nDestination: Japan\nProduct: Arabica\nNet weight: 500 kg"
    try:
        def queue(data=body):
            res=client.post(path+"/document-jobs/invoice",files={"file":("invoice.txt",data,"text/plain")})
            assert res.status_code==202
            return res.json()
        job=queue()
        jid=job["id"]
        assert job["state"]=="queued" and "object_key" not in job
        assert client.get(path+"/document-jobs/"+jid+"/original").content==body
        process_document.run(jid,1)
        process_document.run(jid,1)
        assert client.get(path+"/document-jobs/"+jid).json()["state"]=="succeeded"
        assert client.get(path).json()["documents"]=={}
        assert client.post(path+"/document-jobs/"+jid+"/apply").json()["state"]=="applied"
        assert client.get(path).json()["documents"]["invoice"]["fields"]["net_weight_kg"]=="500"
        conflict=queue()
        process_document.run(conflict["id"],1)
        assert client.put(path+"/documents/invoice/fields",json={"exporter":"Corrected","net_weight_kg":"500"}).status_code==200
        assert client.post(path+"/document-jobs/"+conflict["id"]+"/apply").status_code==409
        bad=queue(b"\xff")
        process_document.run(bad["id"],1)
        assert client.get(path+"/document-jobs/"+bad["id"]).json()["state"]=="failed"
        retry=client.post(path+"/document-jobs/"+bad["id"]+"/retry")
        assert retry.status_code==202 and retry.json()["attempt"]==2
        process_document.run(bad["id"],1)
        assert client.get(path+"/document-jobs/"+bad["id"]).json()["state"]=="queued"
        process_document.run(bad["id"],2)
        assert client.get(path+"/document-jobs/"+bad["id"]).json()["state"]=="failed"
        assert client.get(path+"/document-jobs").json()["enabled"]
    finally:
        with storage.engine().begin() as conn:
            conn.execute(text("DELETE FROM document_jobs WHERE project_id=:pid"),{"pid":pid})
            conn.execute(text("DELETE FROM projects WHERE id=:pid"),{"pid":pid})


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"),reason="Requires migrated PostgreSQL")
def test_jobs_account_scope(tmp_path,monkeypatch):
    monkeypatch.setenv("DATABASE_URL",os.environ["TEST_DATABASE_URL"])
    monkeypatch.setenv("XPORTREADY_JOBS","true")
    monkeypatch.setenv("XPORTREADY_AUTH","required")
    monkeypatch.setenv("XPORTREADY_ORIGIN","http://testserver")
    monkeypatch.setenv("XPORTREADY_COOKIE_SECURE","false")
    monkeypatch.setenv("XPORTREADY_OBJECT_STORE","local")
    monkeypatch.setenv("XPORTREADY_OBJECT_DIR",str(tmp_path))
    monkeypatch.setattr(document_jobs,"submit",lambda jid,attempt:None)
    emails=[uuid.uuid4().hex+"@example.test" for _ in range(2)]
    try:
        with TestClient(app,headers={"Origin":"http://testserver"}) as a, TestClient(app,headers={"Origin":"http://testserver"}) as b:
            for c,email in zip((a,b),emails):
                assert c.post("/api/auth/register",json={"email":email,"password":"synthetic-password"}).status_code==201
            pid=a.post("/api/projects",json={"name":"private","weight_kg":5}).json()["id"]
            path=f"/api/projects/{pid}/document-jobs"
            job=a.post(path+"/invoice",files={"file":("test.txt",b"Exporter: Demo","text/plain")}).json()
            assert b.get(path).status_code==404
            for suffix in ("","/original"):
                assert b.get(path+"/"+job["id"]+suffix).status_code==404
            assert b.post(path+"/"+job["id"]+"/apply").status_code==404
            assert b.post(path+"/"+job["id"]+"/retry").status_code==404
    finally:
        with storage.engine().begin() as conn:
            for email in emails:
                conn.execute(text("DELETE FROM document_jobs WHERE project_id IN (SELECT id FROM projects WHERE owner_id IN (SELECT id FROM accounts WHERE email=:e))"),{"e":email})
                conn.execute(text("DELETE FROM projects WHERE owner_id IN (SELECT id FROM accounts WHERE email=:e)"),{"e":email})
                conn.execute(text("DELETE FROM accounts WHERE email=:e"),{"e":email})


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"),reason="Requires migrated PostgreSQL")
def test_stale_worker_attempt_fencing(tmp_path,monkeypatch):
    from app.tasks import process_document,finish
    monkeypatch.setenv("DATABASE_URL",os.environ["TEST_DATABASE_URL"])
    monkeypatch.setenv("XPORTREADY_JOBS","true")
    monkeypatch.setenv("XPORTREADY_AUTH","local")
    monkeypatch.setenv("XPORTREADY_OBJECT_STORE","local")
    monkeypatch.setenv("XPORTREADY_OBJECT_DIR",str(tmp_path))
    monkeypatch.setattr(document_jobs,"submit",lambda *_:None)
    with TestClient(app) as client:
        pid=client.post("/api/projects",json={"name":"Recovery fixture","weight_kg":500}).json()["id"]
        path=f"/api/projects/{pid}/document-jobs"
        try:
            j=client.post(path+"/invoice",files={"file":("invoice.txt",b"Exporter: Demo\nNet weight: 500 kg","text/plain")}).json()
            jid=j["id"]
            # Model a worker that acquired the job but died before finalizing.
            with storage.engine().begin() as conn:
                conn.execute(text("UPDATE document_jobs SET state='running',run_token='lost-worker',updated_at=now()-interval '6 minutes' WHERE id=:id"),{"id":jid})
            retry=client.post(f"{path}/{jid}/retry")
            assert retry.status_code==202 and retry.json()["attempt"]==2
            process_document.run(jid,1)
            finish(jid,1,"lost-worker","succeeded",result={"fields":{"exporter":"STALE"}})
            assert client.get(f"{path}/{jid}").json()["state"]=="queued"
            process_document.run(jid,2)
            finish(jid,1,"lost-worker","failed",error="STALE")
            result=client.get(f"{path}/{jid}").json()
            assert result["state"]=="succeeded" and result["result"]["fields"]["exporter"]=="Demo"
            assert client.post(f"{path}/{jid}/apply").status_code==200
        finally:
            with storage.engine().begin() as conn:
                conn.execute(text("DELETE FROM document_jobs WHERE project_id=:pid"),{"pid":pid})
                conn.execute(text("DELETE FROM projects WHERE id=:pid"),{"pid":pid})
