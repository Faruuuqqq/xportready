"""Async upload and explicit result application. All user access is project-scoped."""
import hashlib
import json
import logging
import os
import uuid
from pathlib import Path
from typing import Literal
from fastapi import APIRouter, HTTPException, UploadFile, File
from fastapi.responses import Response
from sqlalchemy import text
from starlette.concurrency import run_in_threadpool
from app import storage, object_store

router=APIRouter(prefix="/api/projects",tags=["document jobs"])
log=logging.getLogger(__name__)
PUBLIC="j.id,j.project_id,j.kind,j.filename,j.sha256,j.state,j.attempt,j.result,j.error,j.created_at,j.updated_at"

def enabled():
    return os.getenv("XPORTREADY_JOBS","false")=="true" and storage.backend_name()=="postgresql"

def require_enabled():
    if not enabled():
        raise HTTPException(503,"Async documents require the PostgreSQL jobs profile")

def params(pid,jid=None):
    return {"pid":pid,"jid":jid,"owner":storage.current_owner.get()}

def scoped(conn,pid,jid,lock=False):
    row=conn.execute(text(f"""
        SELECT {PUBLIC},j.object_key,j.base_document
        FROM document_jobs j JOIN projects p ON p.id=j.project_id
        WHERE j.id=:jid AND p.id=:pid AND {storage.project_scope("p",write=lock)}
        {"FOR UPDATE OF j,p" if lock else ""}
    """),params(pid,jid)).mappings().one_or_none()
    if row is None:
        raise HTTPException(404,"Job tidak ditemukan")
    return dict(row)

def public(row):
    return {k:v for k,v in row.items() if k not in {"object_key","base_document","run_token"}}

def submit(jid,attempt):
    from app.tasks import process_document
    try:
        process_document.apply_async(args=[jid,attempt],retry=False)
    except Exception:
        log.warning("Document job dispatch failed")
        with storage.engine().begin() as conn:
            conn.execute(text("""
                UPDATE document_jobs SET state='failed',error='Queue unavailable; retry this job',updated_at=now()
                WHERE id=:id AND attempt=:attempt AND state='queued'
            """),{"id":jid,"attempt":attempt})

def create_job(pid,kind,filename,data):
    p=storage.get_project(pid,write=True)
    if p is None:
        raise HTTPException(404,"Project tidak ditemukan")
    jid=uuid.uuid4().hex
    key=pid+"/"+jid
    object_store.put(key,data)
    try:
        with storage.engine().begin() as conn:
            project=conn.execute(text("SELECT payload FROM projects WHERE id=:pid AND "+storage.project_scope(write=True)+" FOR UPDATE"),params(pid)).scalar_one_or_none()
            if project is None:
                raise HTTPException(404,"Project tidak ditemukan")
            conn.execute(text("""
                INSERT INTO document_jobs(id,project_id,kind,filename,object_key,sha256,base_document,state)
                VALUES (:id,:pid,:kind,:name,:key,:sha,CAST(:base AS jsonb),'queued')
            """),{"id":jid,"pid":pid,"kind":kind,"name":filename,"key":key,
                 "sha":hashlib.sha256(data).hexdigest(),
                 "base":json.dumps(project.get("documents",{}).get(kind))})
            storage.audit_project(conn,pid,"document_job.queued",{"job_id":jid,"kind":kind})
    except Exception:
        try:
            object_store.delete(key)
        except Exception:
            log.warning("Failed to clean up uncommitted object")
        raise
    submit(jid,1)
    with storage.engine().connect() as conn:
        return public(scoped(conn,pid,jid))

@router.get("/{pid}/document-jobs")
def list_jobs(pid:str):
    if not enabled():
        return {"enabled":False,"jobs":[]}
    if storage.get_project(pid) is None:
        raise HTTPException(404,"Project tidak ditemukan")
    with storage.engine().connect() as conn:
        rows=conn.execute(text(f"""
            SELECT {PUBLIC} FROM document_jobs j JOIN projects p ON p.id=j.project_id
            WHERE p.id=:pid AND {storage.project_scope("p")}
            ORDER BY j.created_at DESC LIMIT 50
        """),params(pid)).mappings().all()
    return {"enabled":True,"jobs":[dict(r) for r in rows]}

@router.post("/{pid}/document-jobs/{kind}",status_code=202)
async def enqueue(pid:str,kind:Literal["invoice","packing"],file:UploadFile=File(...)):
    require_enabled()
    if await run_in_threadpool(storage.get_project,pid,True) is None:
        raise HTTPException(404,"Project tidak ditemukan")
    data=await file.read(object_store.MAX_BYTES+1)
    if not 0<len(data)<=object_store.MAX_BYTES:
        raise HTTPException(413,"File kosong atau melebihi 5 MB")
    filename=Path(file.filename or "document").name[:200]
    suffix=Path(filename).suffix.lower()
    if suffix not in {".pdf",".txt"} or (suffix==".pdf" and not data.startswith(b"%PDF")):
        raise HTTPException(400,"Gunakan PDF atau TXT")
    return await run_in_threadpool(create_job,pid,kind,filename,data)

@router.get("/{pid}/document-jobs/{jid}")
def get_job(pid:str,jid:str):
    require_enabled()
    with storage.engine().connect() as conn:
        return public(scoped(conn,pid,jid))

@router.post("/{pid}/document-jobs/{jid}/retry",status_code=202)
def retry_job(pid:str,jid:str):
    require_enabled()
    with storage.engine().begin() as conn:
        scoped(conn,pid,jid,lock=True)
        attempt=conn.execute(text("""
            UPDATE document_jobs SET state='queued',attempt=attempt+1,run_token=NULL,error=NULL,result=NULL,updated_at=now()
            WHERE id=:id AND attempt<5 AND (state='failed' OR
              (state IN ('queued','running') AND updated_at<now()-interval '5 minutes'))
            RETURNING attempt
        """),{"id":jid}).scalar_one_or_none()
        if attempt is None:
            raise HTTPException(409,"Job tidak dapat diulang saat ini")
        storage.audit_project(conn,pid,"document_job.retried",{"job_id":jid,"attempt":attempt})
    submit(jid,attempt)
    return get_job(pid,jid)

@router.post("/{pid}/document-jobs/{jid}/apply")
def apply_job(pid:str,jid:str):
    require_enabled()
    with storage.engine().begin() as conn:
        job=scoped(conn,pid,jid,lock=True)
        if job["state"]=="applied":
            return public(job)
        if job["state"]!="succeeded":
            raise HTTPException(409,"Ekstraksi belum selesai")
        project=conn.execute(text("SELECT payload FROM projects WHERE id=:id"),{"id":pid}).scalar_one()
        docs=project.setdefault("documents",{})
        if docs.get(job["kind"])!=job["base_document"]:
            raise HTTPException(409,"Dokumen berubah setelah job dibuat; unggah ulang agar perubahan tidak tertimpa.")
        docs[job["kind"]]=job["result"]
        conn.execute(text("UPDATE projects SET payload=CAST(:payload AS jsonb) WHERE id=:id"),
                     {"id":pid,"payload":json.dumps(project,ensure_ascii=False,allow_nan=False)})
        conn.execute(text("UPDATE document_jobs SET state='applied',updated_at=now() WHERE id=:id"),{"id":jid})
        storage.audit_project(conn,pid,"document_job.applied",{"job_id":jid})
    return get_job(pid,jid)

@router.get("/{pid}/document-jobs/{jid}/original")
def original(pid:str,jid:str):
    require_enabled()
    with storage.engine().connect() as conn:
        job=scoped(conn,pid,jid)
    try:
        data=object_store.get(job["object_key"])
        if hashlib.sha256(data).hexdigest()!=job["sha256"]:
            raise ValueError("checksum mismatch")
    except Exception:
        raise HTTPException(503,"Dokumen asli tidak tersedia")
    from urllib.parse import quote
    return Response(data,media_type="application/octet-stream",
                    headers={"Content-Disposition":"attachment; filename*=UTF-8''"+quote(job["filename"],safe=""),
                             "X-Content-Type-Options":"nosniff","Cache-Control":"no-store"})
