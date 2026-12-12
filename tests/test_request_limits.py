import asyncio
from fastapi.testclient import TestClient
from app.main import app
from app.request_limits import RequestBodyLimit,JSON_LIMIT,MULTIPART_LIMIT

def test_declared_and_streamed_limits(monkeypatch,tmp_path):
    monkeypatch.setenv("XPORTREADY_AUTH","local")
    monkeypatch.delenv("DATABASE_URL",raising=False)
    monkeypatch.setenv("EXPORTREADY_DB",str(tmp_path/"db"))
    with TestClient(app) as client:
        r=client.post("/api/projects",content=b"x"*(JSON_LIMIT+1))
        assert r.status_code==413 and r.headers["cache-control"]=="no-store"
        assert r.headers["x-content-type-options"]=="nosniff"
        assert client.post("/api/projects",json={"name":"small","weight_kg":5}).status_code==201

def test_raw_asgi_chunks_without_length():
    async def run():
        called=False
        async def downstream(scope,receive,send):
            nonlocal called
            called=True
        messages=iter([{"type":"http.request","body":b"x"*JSON_LIMIT,"more_body":True},
                       {"type":"http.request","body":b"x","more_body":False}])
        async def receive():return next(messages)
        sent=[]
        async def send(m):sent.append(m)
        await RequestBodyLimit(downstream)({"type":"http","path":"/api/projects","method":"POST","headers":[]},receive,send)
        assert not called and sent[0]["status"]==413
    asyncio.run(run())

def test_multipart_budget_and_existing_file_limit(monkeypatch,tmp_path):
    monkeypatch.setenv("XPORTREADY_AUTH","local")
    monkeypatch.delenv("DATABASE_URL",raising=False)
    monkeypatch.setenv("EXPORTREADY_DB",str(tmp_path/"db"))
    with TestClient(app) as client:
        pid=client.post("/api/projects",json={"name":"upload","weight_kg":5}).json()["id"]
        path=f"/api/projects/{pid}/documents/invoice"
        assert client.post(path,files={"file":("a.txt",b"Exporter: Demo","text/plain")}).status_code==200
        assert client.post(path,files={"file":("a.txt",b"x"*MULTIPART_LIMIT,"text/plain")}).status_code==413
        assert client.post(path,files={"file":("a.txt",b"x"*(5*1024*1024+1),"text/plain")}).status_code==413
