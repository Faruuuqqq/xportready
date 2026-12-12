import pytest
from fastapi.testclient import TestClient
from app.main import app,SOURCES
from app.evidence_policy import coverage_gap

@pytest.mark.parametrize("question,reason",[
    ("Berapa persen tarif impor?", "numeric_tariff"),
    ("maximum pesticide residue limit", "residue_limit"),
    ("Is organic certification required?", "organic_certification"),
    ("shipping cost for coffee", "freight_quote"),
])
def test_coverage_gaps(question,reason):
    assert coverage_gap(question)==reason

def test_general_guidance_not_blocked():
    assert coverage_gap("Apa syarat klaim tarif preferensi RCEP?") is None
    assert coverage_gap("Dokumen apa yang harus disiapkan untuk impor?") is None

def test_advisor_abstains_before_provider(tmp_path,monkeypatch):
    from app import main
    monkeypatch.setenv("XPORTREADY_AUTH","local")
    monkeypatch.setenv("EXPORTREADY_DB",str(tmp_path/"test.db"))
    monkeypatch.delenv("DATABASE_URL",raising=False)
    async def forbidden(*args):pytest.fail("Provider must not be called for unsupported coverage")
    monkeypatch.setattr(main,"generate",forbidden)
    with TestClient(app) as client:
        p=client.post("/api/projects",json={"name":"test","weight_kg":5}).json()
        response=client.post("/api/projects/"+p["id"]+"/advisor",json={"question":"Berapa tarif bea masuk kopi dalam persen?"}).json()
        assert response["mode"]=="abstain" and response["sources"]==[]
        assert response["provenance"]["evidence_policy"]=="numeric_tariff"

def test_new_sources_keep_unknown_effectivity():
    additions=[s for s in SOURCES if s["id"] in {"JP-DOC-01","JP-CUSTOMS-01","JP-CUSTOMS-02","JP-ORIGIN-01"}]
    assert len(additions)==4
    assert all(s["effective_from"] is None and s["review_status"]=="curated_unverified_effectivity" for s in additions)
