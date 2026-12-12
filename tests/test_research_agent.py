import pytest
from fastapi.testclient import TestClient
from app import research_agent as agent
from app.main import app

def test_reject_unknown_duplicate_and_foreign_args():
    for calls in ([{"name":"delete_project"}],[{"name":"inspect_requirements","args":{"project_id":"other"}}],
                  [{"name":"inspect_requirements"},{"name":"inspect_requirements"}],
                  [{"name":"search_regulations","args":{"jurisdiction":"US"}}]):
        with pytest.raises(ValueError):agent.validate_calls(calls)

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.delenv("DATABASE_URL",raising=False)
    monkeypatch.setenv("XPORTREADY_AUTH","local")
    monkeypatch.setenv("EXPORTREADY_DB",str(tmp_path/"test.db"))
    monkeypatch.setenv("XPORTREADY_RETRIEVAL","lexical")
    monkeypatch.delenv("XPORTREADY_RERANK",raising=False)
    return TestClient(app)

def test_agent_local_read_only(client):
    p=client.post("/api/projects",json={"name":"Demo","weight_kg":500}).json()
    path="/api/projects/"+p["id"]
    r=client.post(path+"/research-agent",json={"question":"Periksa kesiapan dokumen invoice"})
    assert r.status_code==200,r.text
    value=r.json()
    assert value["selection_mode"]=="local"
    assert {x["tool"] for x in value["results"]}=={"search_regulations","inspect_requirements","inspect_document_findings"}
    assert client.get(path).json()==p
    assert client.post("/api/projects/missing/research-agent",json={"question":"test"}).status_code==404

def test_provider_selected_tool_mock(client,monkeypatch):
    monkeypatch.setattr(agent,"provider_plan",lambda q,p:[{"name":"search_regulations","args":{"jurisdiction":"ID","topic":"documents"}}])
    p=client.post("/api/projects",json={"name":"Demo","weight_kg":500}).json()
    result=client.post("/api/projects/"+p["id"]+"/research-agent",json={"question":"invoice packing list","use_provider":True}).json()
    assert result["selection_mode"]=="gemini_tool_calling"
    assert [s["id"] for s in result["results"][0]["result"]["sources"]]==["ID-DOC-01"]

def test_no_key_fallback(client,monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY",raising=False)
    p=client.post("/api/projects",json={"name":"Demo","weight_kg":500}).json()
    result=client.post("/api/projects/"+p["id"]+"/research-agent",json={"question":"HS code","use_provider":True}).json()
    assert result["selection_mode"]=="local_fallback"


def test_provider_request_is_minimized_and_validated(monkeypatch):
    import httpx
    monkeypatch.setenv("GEMINI_API_KEY","synthetic-key")
    sent={}
    class FakeClient:
        def __init__(self,**kwargs):pass
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def post(self,url,headers,json):
            sent.update(json)
            return httpx.Response(200,request=httpx.Request("POST",url),
                json={"candidates":[{"content":{"parts":[{"functionCall":{"name":"inspect_requirements","args":{}}}]}}]})
    monkeypatch.setattr(agent.httpx,"Client",FakeClient)
    p={"origin":"ID","destination":"JP","name":"PRIVATE NAME","documents":{"invoice":"PRIVATE DOCUMENT"},"roast":"green"}
    assert agent.provider_plan("checklist",p)==[{"name":"inspect_requirements","args":{}}]
    assert "PRIVATE" not in str(sent)
    assert sent["toolConfig"]["functionCallingConfig"]["mode"]=="ANY"
