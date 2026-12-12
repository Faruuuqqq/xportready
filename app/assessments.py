"""Persist immutable report snapshots and explicit human review, scoped to project owners."""
import hashlib
import json
import uuid
from typing import Literal
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from app import storage, vector_search

router=APIRouter(prefix="/api/projects",tags=["assessment workflows"])

def project_hash(project):
    return hashlib.sha256(json.dumps(project,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def require_pg():
    if storage.backend_name()!="postgresql":
        raise HTTPException(503,"Assessment history requires PostgreSQL")

def project_row(conn,pid,lock=False):
    row=conn.execute(text("SELECT payload FROM projects WHERE id=:pid AND "+storage.project_scope(write=lock)+(" FOR UPDATE" if lock else "")),{"pid":pid,"owner":storage.current_owner.get()}).scalar_one_or_none()
    if row is None:raise HTTPException(404,"Project tidak ditemukan")
    return row

def assessment_row(conn,pid,rid):
    row=conn.execute(text("""
        SELECT id,project_id,project_hash,corpus_hash,state,result,review_note,created_at,reviewed_at
        FROM assessment_runs WHERE id=:rid AND project_id=:pid
    """),{"rid":rid,"pid":pid}).mappings().one_or_none()
    if row is None:raise HTTPException(404,"Assessment tidak ditemukan")
    return dict(row)

def annotate(row,p,sources):
    return {**row,"stale":row["project_hash"]!=project_hash(p) or row["corpus_hash"]!=vector_search.corpus_hash(sources)}

@router.get("/{pid}/assessments")
def list_assessments(pid:str):
    if storage.backend_name()!="postgresql":
        return {"enabled":False,"runs":[]}
    from app.main import SOURCES
    with storage.engine().connect() as conn:
        p=project_row(conn,pid)
        rows=conn.execute(text("""
            SELECT id,project_id,project_hash,corpus_hash,state,result,review_note,created_at,reviewed_at
            FROM assessment_runs WHERE project_id=:pid ORDER BY created_at DESC LIMIT 30
        """),{"pid":pid}).mappings().all()
    return {"enabled":True,"runs":[annotate(dict(row),p,SOURCES) for row in rows]}

@router.post("/{pid}/assessments",status_code=201)
def create_assessment(pid:str):
    require_pg()
    from app.main import SOURCES,compare
    from app.assessment_graph import run
    p=storage.get_project(pid,write=True)
    if p is None:raise HTTPException(404,"Project tidak ditemukan")
    result=run(p,SOURCES,compare(p))
    digest=project_hash(p)
    rid=uuid.uuid4().hex
    with storage.engine().begin() as conn:
        current=project_row(conn,pid,lock=True)
        if digest!=project_hash(current):
            raise HTTPException(409,"Proyek berubah; buat assessment baru")
        conn.execute(text("""
            INSERT INTO assessment_runs(id,project_id,project_hash,corpus_hash,state,result)
            VALUES (:id,:pid,:digest,:corpus,'awaiting_review',CAST(:result AS jsonb))
        """),{"id":rid,"pid":pid,"digest":digest,"corpus":vector_search.corpus_hash(SOURCES),"result":json.dumps(result,ensure_ascii=False)})
        storage.audit_project(conn,pid,"assessment.created",{"assessment_id":rid})
        return annotate(assessment_row(conn,pid,rid),current,SOURCES)

class Review(BaseModel):
    decision:Literal["reviewed","rejected"]
    note:str=Field(min_length=1,max_length=1500)

@router.post("/{pid}/assessments/{rid}/review")
def review_assessment(pid:str,rid:str,body:Review):
    require_pg()
    from app.main import SOURCES
    note=body.note.strip()
    if not note:raise HTTPException(422,"Catatan review wajib diisi")
    with storage.engine().begin() as conn:
        p=project_row(conn,pid,lock=True)
        row=annotate(assessment_row(conn,pid,rid),p,SOURCES)
        if row["state"]!="awaiting_review":raise HTTPException(409,"Assessment sudah direview")
        if row["stale"] and body.decision=="reviewed":
            raise HTTPException(409,"Assessment sudah usang; buat assessment baru")
        conn.execute(text("""
            UPDATE assessment_runs SET state=:state,review_note=:note,reviewed_by=:owner,reviewed_at=now()
            WHERE id=:rid AND project_id=:pid AND state='awaiting_review'
        """),{"state":body.decision,"note":note,"owner":storage.current_owner.get(),"rid":rid,"pid":pid})
        storage.audit_project(conn,pid,"assessment.reviewed",{"assessment_id":rid,"decision":body.decision})
        return annotate(assessment_row(conn,pid,rid),p,SOURCES)
