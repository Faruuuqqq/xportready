"""Opt-in monitoring with durable check outcomes."""
import os
from sqlalchemy import text
from app import storage, regulation_watch as watch

def approved_ids():
    return list(dict.fromkeys(s.strip() for s in os.getenv("XPORTREADY_WATCH_SOURCE_IDS","").split(",") if s.strip()))[:20]

def scheduled_enabled():
    return os.getenv("XPORTREADY_WATCH_ENABLED","false")=="true"

def schedule_entries():
    from celery.schedules import crontab
    if not scheduled_enabled():
        return {}
    return {
        "regulation-source-"+str(i):{
            "task":"xportready.check_regulation_source","schedule":crontab(hour=2,minute=i*2),
            "args":(sid,),"options":{"queue":"regulation-watch","expires":3600}
        } for i,sid in enumerate(approved_ids())
    }

def check_source(sid,sources,trigger="scheduled",fetcher=None):
    if trigger not in {"scheduled","manual"}:
        raise ValueError("Unknown trigger")
    if trigger=="scheduled" and (not scheduled_enabled() or sid not in approved_ids()):
        return "disabled"
    source=next((s for s in sources if s["id"]==sid),None)
    if not source or not watch.allowed_url(source["url"],sources):
        raise ValueError("Source not in curated allowlist")
    url=source["url"]
    fetcher=fetcher or watch.fetch_page
    with storage.engine().begin() as conn:
        locked=conn.execute(text("SELECT pg_try_advisory_xact_lock(7219,hashtext(:url))"),{"url":url}).scalar_one()
        if not locked:
            return "busy"
        if trigger=="scheduled":
            recent=conn.execute(text("""
                SELECT EXISTS(SELECT 1 FROM regulation_checks
                  WHERE source_url=:url AND trigger='scheduled'
                  AND checked_at>now()-interval '20 hours')
            """),{"url":url}).scalar_one()
            if recent:
                return "already_checked"
        error=None
        try:
            normalized=fetcher(url,sources)
            with conn.begin_nested():
                outcome=watch.record(url,normalized,sources,connection=conn)
        except Exception as exc:
            outcome="failed"
            error=type(exc).__name__[:100]
        conn.execute(text("""
          INSERT INTO regulation_checks(source_url,outcome,trigger,error_type)
          VALUES(:url,:outcome,:trigger,:error)
        """),{"url":url,"outcome":outcome,"trigger":trigger,"error":error})
        return outcome
