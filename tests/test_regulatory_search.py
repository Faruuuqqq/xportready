from datetime import date
from fastapi.testclient import TestClient
from app.main import app,SOURCES,retrieve
from app import regulatory_search as rs

def test_unknown_effectivity_is_not_verified():
    assert rs.eligibility(SOURCES[0],{"origin":"ID","destination":"JP"})
    assert not rs.eligibility(SOURCES[0],{},as_of=date(2026,12,12))

def test_effective_interval_is_half_open():
    source={**SOURCES[0],"review_status":"verified_effectivity","effective_from":"2025-01-01","effective_until":"2026-01-01"}
    assert rs.eligibility(source,{},as_of=date(2025,1,1))
    assert not rs.eligibility(source,{},as_of=date(2026,1,1))

def test_scope_and_jurisdiction():
    assert not rs.eligibility(SOURCES[0],{"destination":"US"})
    assert not rs.eligibility(SOURCES[0],{},jurisdiction="ID")
    hits,mode,meta=rs.search("invoice packing list",{},SOURCES,retrieve,jurisdiction="ID")
    assert hits and all(h["jurisdiction"]=="ID" for h in hits)
    assert meta["eligible_sources"]==2

def test_reranker_order_and_metadata():
    ranked=rs.rank_candidates("question",SOURCES[:2],1,lambda pairs:[0.1,0.9])
    assert ranked[0]["id"]==SOURCES[1]["id"]
    assert ranked[0]["rerank_score"]==0.9

def test_temporal_abstention_and_scope_api(tmp_path,monkeypatch):
    monkeypatch.delenv("DATABASE_URL",raising=False)
    monkeypatch.setenv("EXPORTREADY_DB",str(tmp_path/"demo.db"))
    monkeypatch.setenv("XPORTREADY_RETRIEVAL","lexical")
    monkeypatch.setenv("XPORTREADY_AUTH","local")
    monkeypatch.delenv("GEMINI_API_KEY",raising=False)
    with TestClient(app) as client:
        pid=client.post("/api/projects",json={"name":"test","weight_kg":500}).json()["id"]
        path=f"/api/projects/{pid}/advisor"
        result=client.post(path,json={"question":"HS code","as_of":"2026-12-12"}).json()
        assert result["mode"]=="abstain" and result["provenance"]["eligible_sources"]==0
        result=client.post(path,json={"question":"invoice packing list","jurisdiction":"ID","topic":"documents"}).json()
        assert [s["id"] for s in result["sources"]]==["ID-DOC-01"]

def test_rerank_failure_is_labeled(monkeypatch):
    monkeypatch.setenv("XPORTREADY_RETRIEVAL","lexical")
    monkeypatch.setenv("XPORTREADY_RERANK","true")
    def fail(*args): raise RuntimeError("model unavailable")
    monkeypatch.setattr(rs,"rank_candidates",fail)
    hits,_,meta=rs.search("invoice packing list",{},SOURCES,retrieve)
    assert hits and meta["reranking"]=="fallback"
