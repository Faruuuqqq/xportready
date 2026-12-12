"""Allowlisted public-page change detection. Observations are not legal amendments."""
import hashlib
import re
from difflib import SequenceMatcher
from html.parser import HTMLParser
from urllib.parse import urlsplit
import httpx
from fastapi import APIRouter,HTTPException
from pydantic import BaseModel,Field
from sqlalchemy import text
from app import storage,regulatory_search

router=APIRouter(prefix="/api/projects",tags=["regulatory monitoring"])
HOSTS={"www.customs.go.jp","www.beacukai.go.id","beacukai.go.id","www.mhlw.go.jp","www.maff.go.jp"}
MAX_BYTES=2*1024*1024
MAX_TEXT=100_000

class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ignored=[]
        self.parts=[]
    def handle_starttag(self,tag,attrs):
        if tag in {"script","style","noscript","svg","head"}:
            self.ignored.append(tag)
    def handle_endtag(self,tag):
        if self.ignored and tag==self.ignored[-1]:
            self.ignored.pop()
    def handle_data(self,data):
        if not self.ignored:self.parts.append(data)

def normalize_html(raw):
    parser=VisibleText()
    parser.feed(raw)
    value=re.sub(r"\s+"," "," ".join(parser.parts)).strip()
    if not value or len(value)>MAX_TEXT:
        raise ValueError("Empty or oversized extracted page")
    return value

def allowed_url(url,sources):
    p=urlsplit(url)
    return (p.scheme=="https" and p.hostname in HOSTS and not p.username and not p.password
            and p.port in (None,443) and url in {s["url"] for s in sources})

def fetch_page(url,sources):
    if not allowed_url(url,sources):raise ValueError("URL not in curated source allowlist")
    with httpx.Client(timeout=15,follow_redirects=False,trust_env=False,
                      headers={"User-Agent":"XportReadyResearchPrototype/0.6 (manual regulatory page comparison)"}) as client:
        with client.stream("GET",url) as response:
            response.raise_for_status()
            if "text/html" not in response.headers.get("content-type","").lower():
                raise ValueError("Only HTML pages are monitored")
            body=bytearray()
            for chunk in response.iter_bytes():
                body.extend(chunk)
                if len(body)>MAX_BYTES:raise ValueError("Page exceeds size limit")
            return normalize_html(body.decode(response.encoding or "utf-8",errors="replace"))

def record(url,normalized,sources,connection=None):
    if not allowed_url(url,sources):raise ValueError("URL not in curated source allowlist")
    if not normalized or len(normalized)>MAX_TEXT:raise ValueError("Invalid page text")
    digest=hashlib.sha256(normalized.encode()).hexdigest()
    from contextlib import nullcontext
    with (nullcontext(connection) if connection is not None else storage.engine().begin()) as conn:
        conn.execute(text("SELECT pg_advisory_xact_lock(hashtext(:url))"),{"url":url})
        latest=conn.execute(text("""
            SELECT id,content_hash FROM regulation_observations WHERE source_url=:url ORDER BY id DESC LIMIT 1
        """),{"url":url}).mappings().one_or_none()
        if latest and latest["content_hash"]==digest:
            conn.execute(text("UPDATE regulation_observations SET last_seen_at=now() WHERE id=:id"),{"id":latest["id"]})
            return "unchanged"
        conn.execute(text("""
            INSERT INTO regulation_observations(source_url,content_hash,normalized_text,previous_id)
            VALUES (:url,:hash,:body,:prev)
        """),{"url":url,"hash":digest,"body":normalized,"prev":latest["id"] if latest else None})
        return "changed" if latest else "baseline"

def change_excerpt(before,after):
    # Bounded preview; never execute or render remote HTML.
    left=before.split()[:1500]
    right=after.split()[:1500]
    matcher=SequenceMatcher(None,left,right,autojunk=True)
    return [{"operation":op,"before":" ".join(left[a:b])[:400],"after":" ".join(right[c:d])[:400]}
            for op,a,b,c,d in matcher.get_opcodes() if op!="equal"][:5]

@router.get("/{pid}/regulation-watch")
def project_watch(pid:str):
    p=storage.get_project(pid)
    if p is None:raise HTTPException(404,"Project tidak ditemukan")
    if storage.backend_name()!="postgresql":return {"enabled":False,"sources":[]}
    from app.main import SOURCES
    grouped={}
    for s in SOURCES:
        if regulatory_search.eligibility(s,p):
            grouped.setdefault(s["url"],[]).append(s)
    results=[]
    with storage.engine().connect() as conn:
        for url,sources in grouped.items():
            rows=conn.execute(text("""
                SELECT id,content_hash,normalized_text,observed_at,last_seen_at,previous_id
                FROM regulation_observations WHERE source_url=:url ORDER BY id DESC LIMIT 2
            """),{"url":url}).mappings().all()
            item={"url":url,"source_ids":[s["id"] for s in sources],"authority":sources[0]["authority"],
                  "status":"not_checked","observed_at":None,"last_seen_at":None,"diff":[]}
            check=conn.execute(text("""
                SELECT outcome,trigger,error_type,checked_at FROM regulation_checks
                WHERE source_url=:url ORDER BY id DESC LIMIT 1
            """),{"url":url}).mappings().one_or_none()
            item["last_check"]=dict(check) if check else None
            checks=conn.execute(text("""
                SELECT outcome,trigger,error_type,checked_at FROM regulation_checks
                WHERE source_url=:url ORDER BY id DESC LIMIT 10
            """),{"url":url}).mappings().all()
            item["check_history"]=[dict(c) for c in checks]
            observations=conn.execute(text("""
                SELECT o.id,o.content_hash,o.observed_at,o.last_seen_at,o.previous_id,
                       r.note AS review_note,r.reviewed_at
                FROM regulation_observations o LEFT JOIN regulation_reviews r
                ON r.observation_id=o.id AND r.project_id=:pid
                WHERE o.source_url=:url ORDER BY o.id DESC LIMIT 10
            """),{"pid":pid,"url":url}).mappings().all()
            item["snapshot_history"]=[dict(o) for o in observations]
            item["review"]=None
            item["observation_id"]=None
            if rows:
                latest=rows[0]
                item["observation_id"]=latest["id"]
                review=conn.execute(text("""
                    SELECT note,reviewed_at FROM regulation_reviews
                    WHERE project_id=:pid AND observation_id=:oid
                """),{"pid":pid,"oid":latest["id"]}).mappings().one_or_none()
                item["review"]=dict(review) if review else None
                item.update(status="change_detected" if latest["previous_id"] else "baseline",
                            observed_at=latest["observed_at"],last_seen_at=latest["last_seen_at"],content_hash=latest["content_hash"])
                if len(rows)>1:item["diff"]=change_excerpt(rows[1]["normalized_text"],latest["normalized_text"])
            results.append(item)
    return {"enabled":True,"sources":results,"notice":"Perubahan teks halaman bukan bukti perubahan hukum. Corpus tidak diperbarui otomatis. Tinjau sumber resmi."}


class WatchReview(BaseModel):
    note:str=Field(min_length=1,max_length=1500)

@router.post("/{pid}/regulation-watch/{oid}/review")
def review_observation(pid:str,oid:int,body:WatchReview):
    if storage.backend_name()!="postgresql":
        raise HTTPException(503,"Regulation review requires PostgreSQL")
    note=body.note.strip()
    if not note:raise HTTPException(422,"Catatan review wajib diisi")
    from app.main import SOURCES
    with storage.engine().begin() as conn:
        p=conn.execute(text("SELECT payload FROM projects WHERE id=:pid AND "+storage.project_scope(write=True)+" FOR UPDATE"),{"pid":pid,"owner":storage.current_owner.get()}).scalar_one_or_none()
        if p is None:raise HTTPException(404,"Project tidak ditemukan")
        obs=conn.execute(text("""
            SELECT source_url,previous_id FROM regulation_observations WHERE id=:oid
        """),{"oid":oid}).mappings().one_or_none()
        eligible={s["url"] for s in SOURCES if regulatory_search.eligibility(s,p)}
        if not obs or obs["source_url"] not in eligible or not obs["previous_id"]:
            raise HTTPException(404,"Perubahan tidak ditemukan")
        conn.execute(text("SELECT pg_advisory_xact_lock(hashtext(:url))"),{"url":obs["source_url"]})
        latest=conn.execute(text("SELECT max(id) FROM regulation_observations WHERE source_url=:url"),{"url":obs["source_url"]}).scalar_one()
        if latest!=oid:raise HTTPException(409,"Snapshot sudah berubah; refresh terlebih dahulu")
        result=conn.execute(text("""
          INSERT INTO regulation_reviews(project_id,observation_id,reviewer_id,note)
          VALUES(:pid,:oid,:owner,:note) ON CONFLICT DO NOTHING RETURNING note,reviewed_at
        """),{"pid":pid,"oid":oid,"owner":storage.current_owner.get(),"note":note}).mappings().one_or_none()
        if not result:raise HTTPException(409,"Perubahan sudah direview")
        storage.audit_project(conn,pid,"regulation.reviewed",{"observation_id":oid})
        return dict(result)
