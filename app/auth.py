"""Opt-in account isolation with opaque sessions, PostgreSQL only.

Local prototype: not a full identity platform; no email verification, MFA,
or password reset yet.
"""
import hashlib
import os
import re
import secrets
import uuid
from functools import lru_cache
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import text
from starlette.concurrency import run_in_threadpool

from app import storage,rate_limit

router = APIRouter(prefix="/api/auth", tags=["auth"])
COOKIE = "xportready_session"
TTL = 8 * 60 * 60
hasher = PasswordHasher()


def enabled():
    return os.getenv("XPORTREADY_AUTH", "local") == "required"


def digest(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def require_config():
    if not enabled():
        raise HTTPException(404, "Account profile is disabled")
    if storage.backend_name() != "postgresql":
        raise HTTPException(503, "Account profile requires PostgreSQL")


def configured_origin():
    return os.getenv("XPORTREADY_ORIGIN", "http://localhost:8000").rstrip("/")


def validate_origin(request):
    if request.headers.get("origin") != configured_origin():
        raise HTTPException(403, "Origin not allowed")


def lookup(token):
    if not token or len(token) > 128:
        return None
    with storage.engine().connect() as conn:
        row = conn.execute(text("""
            SELECT u.id,u.email FROM account_sessions s
            JOIN accounts u ON u.id=s.user_id
            WHERE s.token_hash=:hash AND s.expires_at>now()
        """), {"hash":digest(token)}).mappings().one_or_none()
    return dict(row) if row else None


class Credentials(BaseModel):
    email: str = Field(min_length=3,max_length=254)
    password: str = Field(min_length=12,max_length=128)


def normalize_email(value):
    email=value.strip().casefold()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",email):
        raise HTTPException(422,"Invalid email")
    return email


@lru_cache(maxsize=1)
def dummy_hash():
    return hasher.hash(secrets.token_urlsafe(32))


def issue_session(user, request, response):
    token=secrets.token_urlsafe(32)
    with storage.engine().begin() as conn:
        prior=request.cookies.get(COOKIE)
        if prior and len(prior)<=128:
            conn.execute(text("DELETE FROM account_sessions WHERE token_hash=:hash"),{"hash":digest(prior)})
        conn.execute(text("DELETE FROM account_sessions WHERE expires_at<=now()"))
        conn.execute(text("""
            INSERT INTO account_sessions(token_hash,user_id,expires_at)
            VALUES (:hash,:user,:expiry)
        """),{"hash":digest(token),"user":user["id"],"expiry":datetime.now(timezone.utc)+timedelta(seconds=TTL)})
    response.set_cookie(COOKIE,token,max_age=TTL,httponly=True,samesite="strict",
                        secure=os.getenv("XPORTREADY_COOKIE_SECURE","true")!="false",path="/")
    response.headers["Cache-Control"]="no-store"
    return {"enabled":True,"authenticated":True,"email":user["email"]}


@router.get("/session")
def session(request:Request,response:Response):
    response.headers["Cache-Control"]="no-store"
    if not enabled():
        return {"enabled":False,"authenticated":False}
    require_config()
    user=lookup(request.cookies.get(COOKIE))
    return {"enabled":True,"authenticated":bool(user),**({"email":user["email"]} if user else {})}


@router.post("/register",status_code=201)
def register(body:Credentials,request:Request,response:Response):
    require_config()
    validate_origin(request)
    email=normalize_email(body.email)
    if os.getenv("XPORTREADY_ALLOW_REGISTRATION","true")!="true":
        raise HTTPException(403,"Registration disabled")
    uid=uuid.uuid4().hex
    with storage.engine().begin() as conn:
        row=conn.execute(text("""
            INSERT INTO accounts(id,email,password_hash) VALUES (:id,:email,:password)
            ON CONFLICT(email) DO NOTHING RETURNING id,email
        """),{"id":uid,"email":email,"password":hasher.hash(body.password)}).mappings().one_or_none()
    if not row:
        raise HTTPException(409,"Account already exists")
    return issue_session(dict(row),request,response)


@router.post("/login")
def login(body:Credentials,request:Request,response:Response):
    require_config()
    validate_origin(request)
    email=normalize_email(body.email)
    with storage.engine().connect() as conn:
        row=conn.execute(text("SELECT id,email,password_hash FROM accounts WHERE email=:email"),{"email":email}).mappings().one_or_none()
    stored=row["password_hash"] if row else dummy_hash()
    try:
        valid=hasher.verify(stored,body.password)
    except VerificationError:
        valid=False
    if not row or not valid:
        raise HTTPException(401,"Invalid credentials")
    return issue_session(dict(row),request,response)


@router.post("/logout")
def logout(request:Request,response:Response):
    require_config()
    validate_origin(request)
    token=request.cookies.get(COOKIE)
    if token and len(token)<=128:
        with storage.engine().begin() as conn:
            conn.execute(text("DELETE FROM account_sessions WHERE token_hash=:hash"),{"hash":digest(token)})
    response.delete_cookie(COOKIE,path="/",secure=os.getenv("XPORTREADY_COOKIE_SECURE","true")!="false",httponly=True,samesite="strict")
    response.headers["Cache-Control"]="no-store"
    return {"enabled":True,"authenticated":False}


async def project_access(request, call_next):
    path=request.url.path
    organization=path=="/api/organizations" or path.startswith("/api/organizations/")
    protected=organization or path=="/api/projects" or path.startswith("/api/projects/")
    if not protected:
        return await call_next(request)
    owner=None
    if organization and not enabled():
        return JSONResponse({"detail":"Organization requires authentication"},status_code=404)
    if enabled():
        try:
            require_config()
            if request.method not in {"GET","HEAD","OPTIONS"}:
                validate_origin(request)
            user=await run_in_threadpool(lookup,request.cookies.get(COOKIE))
            if not user:
                blocked=await rate_limit.enforce(request,category_override="unauthenticated")
                if blocked:return blocked
                raise HTTPException(401,"Authentication required")
            owner=user["id"]
        except HTTPException as exc:
            return JSONResponse({"detail":exc.detail},status_code=exc.status_code,headers={"Cache-Control":"no-store"})
    blocked=await rate_limit.enforce(request,owner)
    if blocked:return blocked
    token=storage.current_owner.set(owner)
    try:
        response=await call_next(request)
        response.headers["Cache-Control"]="no-store"
        return response
    finally:
        storage.current_owner.reset(token)
