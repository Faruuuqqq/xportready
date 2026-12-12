"""Integration test against a real broker, worker, S3-compatible object store and PostgreSQL."""
import os
import subprocess
import sys
import time
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from app.main import app
from app import storage, object_store

@pytest.mark.skipif(os.getenv("XPORTREADY_TEST_REAL_JOBS")!="true",reason="Requires dedicated Redis, SeaweedFS, and PostgreSQL")
def test_real_worker_pipeline(monkeypatch,tmp_path):
    monkeypatch.setenv("DATABASE_URL",os.environ["TEST_DATABASE_URL"])
    monkeypatch.setenv("XPORTREADY_JOBS","true")
    monkeypatch.setenv("XPORTREADY_AUTH","local")
    monkeypatch.setenv("XPORTREADY_OBJECT_STORE","s3")
    from app.tasks import celery_app
    assert celery_app.conf.broker_url == os.environ["CELERY_BROKER_URL"]
    body=b"Exporter: Demo Coffee\nDestination: Japan\nProduct: Arabica\nNet weight: 500 kg"
    log=tmp_path/"worker.log"
    pid=None
    key=None
    with log.open("w") as stream:
        worker=subprocess.Popen([sys.executable,"-m","celery","-A","app.tasks:celery_app","worker",
                                 "--pool=solo","--concurrency=1","--loglevel=WARNING","--without-gossip","--without-mingle"],
                                stdout=stream,stderr=subprocess.STDOUT,env=os.environ.copy())
        try:
            with TestClient(app) as client:
                created=client.post("/api/projects",json={"name":"Real worker demo","weight_kg":500})
                assert created.status_code==201
                pid=created.json()["id"]
                path=f"/api/projects/{pid}"
                upload=client.post(path+"/document-jobs/invoice",files={"file":("invoice.txt",body,"text/plain")})
                assert upload.status_code==202,upload.text
                jid=upload.json()["id"]
                key=pid+"/"+jid
                deadline=time.monotonic()+90
                while time.monotonic()<deadline:
                    assert worker.poll() is None,"Celery worker exited early"
                    job=client.get(path+"/document-jobs/"+jid).json()
                    if job["state"] in {"succeeded","failed"}:
                        break
                    time.sleep(0.5)
                assert job["state"]=="succeeded",job
                assert job["result"]["fields"]["net_weight_kg"]=="500"
                assert client.get(path+"/document-jobs/"+jid+"/original").content==body
                # Direct unauthenticated S3 reads must fail.
                import boto3
                from botocore import UNSIGNED
                from botocore.config import Config
                from botocore.exceptions import ClientError
                anonymous=boto3.client("s3",endpoint_url=os.environ["XPORTREADY_S3_ENDPOINT"],region_name="us-east-1",config=Config(signature_version=UNSIGNED,s3={"addressing_style":"path"}))
                with pytest.raises(ClientError) as denied:
                    anonymous.get_object(Bucket=object_store.bucket(),Key=key)
                assert denied.value.response["ResponseMetadata"]["HTTPStatusCode"] in (401,403)
                assert client.post(path+"/document-jobs/"+jid+"/apply").status_code==200
                assert client.get(path).json()["documents"]["invoice"]["fields"]["exporter"]=="Demo Coffee"
        finally:
            worker.terminate()
            try:
                worker.wait(timeout=15)
            except subprocess.TimeoutExpired:
                worker.kill()
                worker.wait()
            if pid:
                with storage.engine().begin() as conn:
                    conn.execute(text("DELETE FROM document_jobs WHERE project_id=:pid"),{"pid":pid})
                    conn.execute(text("DELETE FROM projects WHERE id=:pid"),{"pid":pid})
            if key:
                object_store.delete(key)
    print(log.read_text(encoding="utf-8",errors="replace"))
