import asyncio
from app import auth,rate_limit,storage
from app.request_pipeline import RequestPipeline
from starlette.responses import JSONResponse

def test_principal_isolated_and_reset(monkeypatch):
    async def authorize(request):
        return request.headers["x-test-principal"],None
    monkeypatch.setattr(auth,"authorize",authorize)
    async def run():
        seen=[]
        gate=asyncio.Event()
        async def downstream(scope,receive,send):
            expected=storage.current_owner.get()
            seen.append(expected)
            if len(seen)==2:gate.set()
            await gate.wait()
            assert storage.current_owner.get()==expected
            await JSONResponse({"owner":expected})(scope,receive,send)
        pipeline=RequestPipeline(downstream)
        async def request(principal):
            sent=[]
            async def receive():return {"type":"http.request","body":b"","more_body":False}
            async def send(m):sent.append(m)
            scope={"type":"http","path":"/api/projects","method":"GET","scheme":"http","headers":[(b"x-test-principal",principal.encode())],"server":("test",80),"client":("test",1),"query_string":b""}
            assert storage.current_owner.get() is None
            await pipeline(scope,receive,send)
            assert storage.current_owner.get() is None
            assert sent[0]["status"]==200
            assert (b"cache-control",b"no-store") in sent[0]["headers"]
        await asyncio.gather(request("A"),request("B"))
        assert sorted(seen)==["A","B"]
    asyncio.run(run())

def test_early_auth_denial_has_headers(monkeypatch):
    async def authorize(request):return None,JSONResponse({"detail":"Denied"},status_code=401)
    monkeypatch.setattr(auth,"authorize",authorize)
    async def run():
        async def downstream(*args):raise AssertionError("Unauthorized request reached handler")
        async def receive():return {"type":"http.request","body":b"","more_body":False}
        sent=[]
        async def send(m):sent.append(m)
        await RequestPipeline(downstream)({"type":"http","path":"/api/projects","method":"GET","scheme":"http","headers":[],"server":("test",80),"client":("test",1),"query_string":b""},receive,send)
        assert sent[0]["status"]==401
        assert (b"cache-control",b"no-store") in sent[0]["headers"]
        assert (b"x-content-type-options",b"nosniff") in sent[0]["headers"]
    asyncio.run(run())
