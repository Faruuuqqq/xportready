"""Celery worker with durable PostgreSQL job state and fenced attempts."""
import hashlib
import os
import uuid
from pathlib import Path
from celery import Celery
from sqlalchemy import text
from app import storage, object_store, document_text
from app.document_parser import parse_document

celery_app=Celery("xportready",broker=os.getenv("CELERY_BROKER_URL","redis://localhost:6379/0"))
celery_app.conf.update(task_serializer="json",accept_content=["json"],task_ignore_result=True,
    task_acks_late=True,task_reject_on_worker_lost=True,worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,broker_connection_timeout=4,
    task_soft_time_limit=100,task_time_limit=120,broker_transport_options={"visibility_timeout":300})

def finish(jid,attempt,token,state,result=None,error=None):
    import json
    with storage.engine().begin() as conn:
        conn.execute(text("""
            UPDATE document_jobs SET state=:state,result=CAST(:result AS jsonb),error=:error,updated_at=now()
            WHERE id=:id AND attempt=:attempt AND run_token=:token AND state='running'
        """),{"state":state,"result":json.dumps(result,ensure_ascii=False),"error":error,
              "id":jid,"attempt":attempt,"token":token})

@celery_app.task(bind=True,name="xportready.process_document",max_retries=2)
def process_document(self,jid,attempt):
    token=uuid.uuid4().hex
    with storage.engine().begin() as conn:
        job=conn.execute(text("""
            UPDATE document_jobs SET state='running',run_token=:token,updated_at=now()
            WHERE id=:id AND attempt=:attempt AND state='queued'
            RETURNING object_key,filename,sha256
        """),{"id":jid,"attempt":attempt,"token":token}).mappings().one_or_none()
    if not job:
        return
    try:
        data=object_store.get(job["object_key"])
    except Exception:
        if self.request.retries<self.max_retries:
            finish(jid,attempt,token,"queued")
            raise self.retry(countdown=2**(self.request.retries+1))
        finish(jid,attempt,token,"failed",error="Object storage unavailable")
        return
    if hashlib.sha256(data).hexdigest()!=job["sha256"]:
        finish(jid,attempt,token,"failed",error="File checksum mismatch")
        return
    try:
        parsed=parse_document(data,job["filename"],Path(job["filename"]).suffix.lower())
    except document_text.DocumentError as exc:
        finish(jid,attempt,token,"failed",error=str(exc))
        return
    except Exception:
        finish(jid,attempt,token,"failed",error="Document extraction failed")
        return
    finish(jid,attempt,token,"succeeded",result=parsed)


from app.watch_scheduler import schedule_entries
celery_app.conf.timezone="UTC"
celery_app.conf.beat_schedule=schedule_entries()
celery_app.conf.task_routes={"xportready.check_regulation_source":{"queue":"regulation-watch"}}

@celery_app.task(name="xportready.check_regulation_source",soft_time_limit=45,time_limit=60)
def check_regulation_source(source_id):
    from app.main import SOURCES
    from app.watch_scheduler import check_source
    return check_source(source_id,SOURCES)
