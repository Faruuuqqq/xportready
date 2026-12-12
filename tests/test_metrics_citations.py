from fastapi.testclient import TestClient
from prometheus_client import REGISTRY
from app.main import app
from app import citations

def test_structural_citations():
    allowed={"JP-HS-01"}
    assert citations.validate("Kandidat HS [JP-HS-01]",allowed)=="valid"
    assert citations.validate("Kandidat HS [JP-HS-99]",allowed)=="unknown_reference"
    assert citations.validate("Kandidat HS",allowed)=="missing"
    assert citations.validate("Kandidat HS [JP-HS-01]\n\nUnsupported paragraph",allowed)=="uncited_paragraph"
    assert citations.validate("Kandidat HS [JP-HS-01] [JP-HS-FAKE]",allowed)=="invalid_reference"

def test_metrics_do_not_use_project_ids_or_questions(tmp_path,monkeypatch):
    monkeypatch.delenv("DATABASE_URL",raising=False)
    monkeypatch.setenv("EXPORTREADY_DB",str(tmp_path/"demo.db"))
    monkeypatch.setenv("XPORTREADY_AUTH","local")
    monkeypatch.setenv("XPORTREADY_RETRIEVAL","lexical")
    monkeypatch.setenv("XPORTREADY_RERANK","false")
    monkeypatch.delenv("GEMINI_API_KEY",raising=False)
    with TestClient(app) as client:
        p=client.post("/api/projects",json={"name":"PRIVATE-DEMO","weight_kg":5}).json()
        r=client.post("/api/projects/"+p["id"]+"/advisor",json={"question":"xyzzy plugh quux"})
        assert r.status_code==200 and r.json()["mode"]=="abstain"
    from prometheus_client import generate_latest
    data=generate_latest(REGISTRY).decode()
    assert 'xportready_advisor_answers_total{mode="abstain"}' in data
    assert 'route="/api/projects/{pid}/advisor"' in data
    assert p["id"] not in data and "PRIVATE-DEMO" not in data and "xyzzy" not in data
