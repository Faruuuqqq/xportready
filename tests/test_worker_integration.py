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


@pytest.mark.skipif(os.getenv("XPORTREADY_TEST_REAL_JOBS")!="true",reason="Requires dedicated Redis, SeaweedFS, and PostgreSQL")
def test_live_worker_kill_and_manual_retry(monkeypatch,tmp_path):
    """Actually kill a dedicated worker after claim; accelerate only the retry clock."""
    import uuid
    from app.tasks import celery_app
    monkeypatch.setenv("DATABASE_URL",os.environ["TEST_DATABASE_URL"])
    monkeypatch.setenv("XPORTREADY_JOBS","true")
    monkeypatch.setenv("XPORTREADY_AUTH","local")
    monkeypatch.setenv("XPORTREADY_OBJECT_STORE","s3")
    queue="crash-drill-"+uuid.uuid4().hex
    monkeypatch.setitem(celery_app.conf,"task_default_queue",queue)
    marker=tmp_path/"claimed"
    monkeypatch.setenv("CRASH_DRILL_MARKER",str(marker))
    body=b"Exporter: Crash Recovery Demo\nDestination: Japan\nProduct: Arabica\nNet weight: 500 kg"
    workers=[]
    keys=[]
    pid=None
    # This test-only child pauses after the database claim, immediately before reading
    # the object. No crash hooks are added to production code.
    pause_script="""
import os,time
from pathlib import Path
from app.tasks import celery_app
from app import object_store
def pause(key):
    Path(os.environ['CRASH_DRILL_MARKER']).write_text('claimed')
    time.sleep(300)
    raise RuntimeError('test worker should have been killed')
object_store.get=pause
celery_app.worker_main(['worker','--pool=solo','--concurrency=1','--loglevel=WARNING','--without-gossip','--without-mingle','-Q',os.environ['CRASH_DRILL_QUEUE']])
"""
    monkeypatch.setenv("CRASH_DRILL_QUEUE",queue)
    with (tmp_path/"crash-worker.log").open("w") as log:
        def start(crashing):
            cmd=[sys.executable,"-c",pause_script] if crashing else [sys.executable,"-m","celery","-A","app.tasks:celery_app","worker","--pool=solo","--concurrency=1","--loglevel=WARNING","--without-gossip","--without-mingle","-Q",queue]
            worker=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,env=os.environ.copy())
            workers.append(worker)
            return worker
        def await_state(client,url,states,worker,timeout=75):
            deadline=time.monotonic()+timeout
            while time.monotonic()<deadline:
                assert worker.poll() is None,"Worker exited unexpectedly"
                r=client.get(url)
                assert r.status_code==200
                j=r.json()
                if j["state"] in states:return j
                time.sleep(.25)
            pytest.fail("Job did not reach expected state")
        try:
            crashing=start(True)
            with TestClient(app) as client:
                pid=client.post("/api/projects",json={"name":"Crash drill","weight_kg":500}).json()["id"]
                path="/api/projects/"+pid+"/document-jobs"
                def enqueue(kind):
                    r=client.post(path+"/"+kind,files={"file":(kind+".txt",body,"text/plain")})
                    assert r.status_code==202,r.text
                    jid=r.json()["id"]
                    keys.append(pid+"/"+jid)
                    return jid
                jid=enqueue("invoice")
                await_state(client,path+"/"+jid,{"running"},crashing)
                deadline=time.monotonic()+15
                while not marker.exists() and time.monotonic()<deadline:
                    time.sleep(.1)
                assert marker.exists(),"Crash hook not reached"
                crashing.kill()
                crashing.wait(timeout=10)
                assert client.get(path+"/"+jid).json()["state"]=="running"
                assert client.post(path+"/"+jid+"/retry").status_code==409
                # Accelerate the elapsed lease time; the worker was really killed.
                with storage.engine().begin() as conn:
                    conn.execute(text("UPDATE document_jobs SET updated_at=now()-interval '6 minutes' WHERE id=:id"),{"id":jid})
                retry=client.post(path+"/"+jid+"/retry")
                assert retry.status_code==202 and retry.json()["attempt"]==2
                restarted=start(False)
                extra=enqueue("packing")
                for ident in (jid,extra):
                    result=await_state(client,path+"/"+ident,{"succeeded","failed"},restarted)
                    assert result["state"]=="succeeded",result
                    assert result["result"]["fields"]["net_weight_kg"]=="500"
                    assert client.get(path+"/"+ident+"/original").content==body
                    assert client.post(path+"/"+ident+"/apply").status_code==200
                assert client.get(path+"/"+jid).json()["attempt"]==2
        finally:
            for worker in workers:
                if worker.poll() is None:
                    worker.terminate()
                    try:worker.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        worker.kill();worker.wait()
            if pid:
                with storage.engine().begin() as conn:
                    conn.execute(text("DELETE FROM document_jobs WHERE project_id=:pid"),{"pid":pid})
                    conn.execute(text("DELETE FROM projects WHERE id=:pid"),{"pid":pid})
            for key in keys:object_store.delete(key)
    print((tmp_path/"crash-worker.log").read_text(encoding="utf-8",errors="replace"))
