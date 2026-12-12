"""Opt-in shared fixed-window limits. Never trust client-supplied forwarding headers."""
import hashlib
import os
from functools import lru_cache
from redis import Redis
from redis.exceptions import RedisError
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse

SCRIPT="""
local count=redis.call('INCR',KEYS[1])
if count==1 then redis.call('EXPIRE',KEYS[1],ARGV[1]) end
return {count,redis.call('TTL',KEYS[1])}
"""

@lru_cache(maxsize=4)
def connection(url):
    return Redis.from_url(url,socket_connect_timeout=1,socket_timeout=1)

def consume(category,subject,limit,seconds):
    url=os.getenv("XPORTREADY_RATE_LIMIT_REDIS_URL")
    if not url:raise RuntimeError("Rate limit Redis URL required")
    digest=hashlib.sha256(subject.encode()).hexdigest()
    key="xportready:ratelimit:v1:"+category+":"+digest
    count,ttl=connection(url).eval(SCRIPT,1,key,seconds)
    return count<=limit,max(1,ttl)

def policy(path,method,owner,peer):
    if method=="POST" and path.rstrip("/") in {"/api/auth/login","/api/auth/register"}:
        return ("auth",peer,10,60)
    if path.startswith("/api/projects") and method=="POST":
        if path.rstrip("/").endswith(("/advisor","/research-agent")):
            return ("ai",owner or peer,12,60)
        if "/documents/" in path or "/document-jobs/" in path:
            return ("upload",owner or peer,10,60)
    return ("api",owner or peer,120,60)

async def enforce(request,owner=None,category_override=None):
    if os.getenv("XPORTREADY_RATE_LIMIT","false")!="true":return None
    peer=request.client.host if request.client else "unknown"
    category,subject,limit,seconds=policy(request.url.path,request.method,owner,peer)
    if category_override=="unauthenticated":
        category,subject,limit,seconds="unauthenticated",peer,60,60
    try:
        allowed,retry=await run_in_threadpool(consume,category,subject,limit,seconds)
    except (RedisError,RuntimeError,ValueError):
        return JSONResponse({"detail":"Request protection temporarily unavailable"},503,headers={"Retry-After":"5","Cache-Control":"no-store"})
    if not allowed:
        return JSONResponse({"detail":"Too many requests"},429,headers={"Retry-After":str(retry),"Cache-Control":"no-store"})
    return None

async def public_auth_limit(request,call_next):
    if request.method=="POST" and request.url.path.rstrip("/") in {"/api/auth/login","/api/auth/register"}:
        blocked=await enforce(request)
        if blocked:return blocked
    return await call_next(request)

async def response_headers(request,call_next):
    response=await call_next(request)
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["X-Frame-Options"]="DENY"
    response.headers["Referrer-Policy"]="no-referrer"
    response.headers["Permissions-Policy"]="camera=(), microphone=(), geolocation=()"
    if os.getenv("XPORTREADY_PUBLIC_PROFILE","false")=="true":
        response.headers["Strict-Transport-Security"]="max-age=31536000"
    return response
