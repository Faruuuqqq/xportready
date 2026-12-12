"""Allowlisted public-page change detection. Observations are not legal amendments."""
import hashlib
import re
from difflib import SequenceMatcher
from html.parser import HTMLParser
from urllib.parse import urlsplit
import httpx
from fastapi import APIRouter,HTTPException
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

def record(url,normalized,sources):
    if not allowed_url(url,sources):raise ValueError("URL not in curated source allowlist")
    if not normalized or len(normalized)>MAX_TEXT:raise ValueError("Invalid page text")
    digest=hashlib.sha256(normalized.encode()).hexdigest()
    with storage.engine().begin() as conn:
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
            if rows:
                latest=rows[0]
                item.update(status="change_detected" if latest["previous_id"] else "baseline",
                            observed_at=latest["observed_at"],last_seen_at=latest["last_seen_at"],content_hash=latest["content_hash"])
                if len(rows)>1:item["diff"]=change_excerpt(rows[1]["normalized_text"],latest["normalized_text"])
            results.append(item)
    return {"enabled":True,"sources":results,"notice":"Perubahan teks halaman bukan bukti perubahan hukum. Corpus tidak diperbarui otomatis. Tinjau sumber resmi."}
