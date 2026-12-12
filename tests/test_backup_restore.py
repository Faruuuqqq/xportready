"""Destructive only to randomly named synthetic databases in a disposable CI service."""
import os
import shutil
import subprocess
import uuid
import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from fastapi.testclient import TestClient
from app.main import app
from app import storage,document_jobs

@pytest.mark.skipif(os.getenv("XPORTREADY_TEST_RESTORE")!="true",reason="Dedicated disposable Docker PostgreSQL service required")
def test_database_and_original_restore(monkeypatch,tmp_path):
    container=os.environ["TEST_DB_CONTAINER"]
    url=make_url(os.environ["TEST_DATABASE_URL"])
    suffix=uuid.uuid4().hex[:12]
    source="drill_source_"+suffix
    target="drill_restore_"+suffix
    def db(*args,**kwargs):
        return subprocess.run(["docker","exec","-i",container,*args],check=True,**kwargs)
    def select(name):
        monkeypatch.setenv("DATABASE_URL",url.set(database=name).render_as_string(hide_password=False))
    monkeypatch.setenv("XPORTREADY_AUTH","required")
    monkeypatch.setenv("XPORTREADY_ORIGIN","http://testserver")
    monkeypatch.setenv("XPORTREADY_COOKIE_SECURE","false")
    monkeypatch.setenv("XPORTREADY_ALLOW_REGISTRATION","true")
    monkeypatch.setenv("XPORTREADY_RATE_LIMIT","false")
    monkeypatch.setenv("XPORTREADY_JOBS","true")
    monkeypatch.setenv("XPORTREADY_OBJECT_STORE","local")
    originals=tmp_path/"originals"
    monkeypatch.setenv("XPORTREADY_OBJECT_DIR",str(originals))
    monkeypatch.setattr(document_jobs,"submit",lambda *_:None)
    creds={"email":"restore@example.test","password":"synthetic-password"}
    outsider={"email":"outsider@example.test","password":"synthetic-password"}
    body=b"Exporter: Restore Demo\nNet weight: 500 kg"
    created=[]
    try:
        for name in (source,target):
            db("createdb","-U",url.username,name)
            created.append(name)
        select(source)
        subprocess.run(["alembic","upgrade","head"],check=True,env=os.environ.copy())
        with TestClient(app,headers={"Origin":"http://testserver"}) as client:
            assert client.post("/api/auth/register",json=creds).status_code==201
            oid=client.post("/api/organizations",json={"name":"Restore company"}).json()["id"]
            pid=client.post("/api/projects?organization_id="+oid,json={"name":"Restore project","weight_kg":500}).json()["id"]
            path="/api/projects/"+pid
            job=client.post(path+"/document-jobs/invoice",files={"file":("invoice.txt",body,"text/plain")})
            assert job.status_code==202
            jid=job.json()["id"]
            from app.tasks import process_document
            process_document.run(jid,1)
            assert client.post(path+"/document-jobs/"+jid+"/apply").status_code==200
            expected=client.get(path+"/report").json()
            expected_audit=client.get("/api/organizations/"+oid+"/audit").json()
            original_path=path+"/document-jobs/"+jid+"/original"
            assert client.get(original_path).content==body
            with TestClient(app,headers={"Origin":"http://testserver"}) as other:
                assert other.post("/api/auth/register",json=outsider).status_code==201
                assert other.get(original_path).status_code==404
        # Writes are quiesced during both database and filesystem backups.
        dump=tmp_path/"synthetic.dump"
        with dump.open("wb") as f:
            db("pg_dump","-U",url.username,"-Fc",source,stdout=f)
        backup=tmp_path/"objects-backup"
        shutil.copytree(originals,backup)
        with dump.open("rb") as f:
            db("pg_restore","-U",url.username,"--exit-on-error","--no-owner","-d",target,stdin=f)
        restored=tmp_path/"objects-restored"
        shutil.copytree(backup,restored)
        select(target)
        monkeypatch.setenv("XPORTREADY_OBJECT_DIR",str(restored))
        # Restored session tokens are deliberately invalidated.
        with storage.engine().begin() as conn:
            conn.execute(text("DELETE FROM account_sessions"))
        with TestClient(app,headers={"Origin":"http://testserver"}) as client:
            assert client.post("/api/auth/login",json=creds).status_code==200
            assert client.get(path+"/report").json()==expected
            assert client.get("/api/organizations/"+oid+"/audit").json()==expected_audit
            assert client.get(original_path).content==body
        with TestClient(app,headers={"Origin":"http://testserver"}) as other:
            assert other.post("/api/auth/login",json=outsider).status_code==200
            assert other.get(original_path).status_code==404
    finally:
        storage.engine_for.cache_clear()
        for name in reversed(created):
            db("dropdb","--force","-U",url.username,name)
