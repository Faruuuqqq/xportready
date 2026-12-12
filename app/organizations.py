"""Organization membership for authenticated synthetic demo accounts."""
import uuid
from typing import Literal
from fastapi import APIRouter,HTTPException
from pydantic import BaseModel,Field
from sqlalchemy import text
from app import storage,auth

router=APIRouter(prefix="/api/organizations",tags=["organizations"])

def actor():
    auth.require_config()
    uid=storage.current_owner.get()
    if not uid:raise HTTPException(401,"Authentication required")
    return uid

def membership(conn,oid,manage=False,lock=False):
    uid=actor()
    if lock:
        conn.execute(text("SELECT id FROM organizations WHERE id=:oid FOR UPDATE"),{"oid":oid})
    role=conn.execute(text("SELECT role FROM organization_members WHERE organization_id=:oid AND user_id=:uid"),{"oid":oid,"uid":uid}).scalar_one_or_none()
    if role is None:raise HTTPException(404,"Organization not found")
    if manage and role not in {"owner","admin"}:raise HTTPException(403,"Insufficient organization role")
    return role

class OrganizationInput(BaseModel):
    name:str=Field(min_length=1,max_length=100)

class MemberInput(BaseModel):
    email:str=Field(min_length=3,max_length=254)
    role:Literal["admin","editor","viewer"]

@router.get("")
def list_organizations():
    uid=actor()
    with storage.engine().connect() as conn:
        return [dict(r) for r in conn.execute(text("""
            SELECT o.id,o.name,m.role FROM organizations o JOIN organization_members m
            ON o.id=m.organization_id WHERE m.user_id=:uid ORDER BY o.created_at DESC,o.id
        """),{"uid":uid}).mappings()]

@router.post("",status_code=201)
def create_organization(body:OrganizationInput):
    uid=actor()
    name=body.name.strip()
    if not name:raise HTTPException(422,"Organization name required")
    oid=uuid.uuid4().hex
    with storage.engine().begin() as conn:
        conn.execute(text("INSERT INTO organizations(id,name) VALUES(:oid,:name)"),{"oid":oid,"name":name})
        conn.execute(text("INSERT INTO organization_members(organization_id,user_id,role) VALUES(:oid,:uid,'owner')"),{"oid":oid,"uid":uid})
        storage.audit(conn,oid,"organization.created",oid)
    return {"id":oid,"name":name,"role":"owner"}

@router.get("/{oid}/members")
def members(oid:str):
    with storage.engine().connect() as conn:
        membership(conn,oid,manage=True)
        return [dict(r) for r in conn.execute(text("""
            SELECT a.id,a.email,m.role,m.created_at FROM organization_members m
            JOIN accounts a ON a.id=m.user_id WHERE m.organization_id=:oid ORDER BY m.created_at,a.id
        """),{"oid":oid}).mappings()]

@router.put("/{oid}/members")
def set_member(oid:str,body:MemberInput):
    email=auth.normalize_email(body.email)
    with storage.engine().begin() as conn:
        role=membership(conn,oid,manage=True,lock=True)
        target=conn.execute(text("SELECT id FROM accounts WHERE email=:email"),{"email":email}).scalar_one_or_none()
        if not target:raise HTTPException(404,"Demo account not found")
        prior=conn.execute(text("SELECT role FROM organization_members WHERE organization_id=:oid AND user_id=:uid"),{"oid":oid,"uid":target}).scalar_one_or_none()
        if prior=="owner" or (role!="owner" and (prior=="admin" or body.role=="admin")):
            raise HTTPException(403,"Cannot modify protected role")
        conn.execute(text("""
            INSERT INTO organization_members(organization_id,user_id,role) VALUES(:oid,:uid,:role)
            ON CONFLICT(organization_id,user_id) DO UPDATE SET role=excluded.role
        """),{"oid":oid,"uid":target,"role":body.role})
        storage.audit(conn,oid,"member.role_set",target,{"previous_role":prior,"role":body.role})
        return {"id":target,"email":email,"role":body.role}

@router.delete("/{oid}/members/{uid}")
def remove_member(oid:str,uid:str):
    with storage.engine().begin() as conn:
        role=membership(conn,oid,manage=True,lock=True)
        prior=conn.execute(text("SELECT role FROM organization_members WHERE organization_id=:oid AND user_id=:uid"),{"oid":oid,"uid":uid}).scalar_one_or_none()
        if prior is None:raise HTTPException(404,"Member not found")
        if prior=="owner" or (role!="owner" and prior=="admin"):
            raise HTTPException(403,"Cannot remove protected role")
        conn.execute(text("DELETE FROM organization_members WHERE organization_id=:oid AND user_id=:uid"),{"oid":oid,"uid":uid})
        storage.audit(conn,oid,"member.removed",uid,{"previous_role":prior})
        return {"removed":True}

@router.get("/{oid}/audit")
def audit_log(oid:str):
    with storage.engine().connect() as conn:
        membership(conn,oid,manage=True)
        return [dict(r) for r in conn.execute(text("""
            SELECT id,actor_id,action,target_id,details,created_at FROM organization_audit
            WHERE organization_id=:oid ORDER BY id DESC LIMIT 100
        """),{"oid":oid}).mappings()]
