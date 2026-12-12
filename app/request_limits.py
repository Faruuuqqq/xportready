"""Bound request bytes before FastAPI parses JSON or multipart forms."""
import re
from anyio import fail_after
from starlette.responses import JSONResponse

JSON_LIMIT=64*1024
MULTIPART_LIMIT=6*1024*1024
UPLOAD=re.compile(r"^/api/projects/[^/]+/(documents|document-jobs)/(invoice|packing)/?$")

class RequestBodyLimit:
    def __init__(self,app):
        self.app=app

    async def __call__(self,scope,receive,send):
        if scope["type"]!="http" or not scope["path"].startswith("/api/") or scope["method"] not in {"POST","PUT","PATCH","DELETE"}:
            return await self.app(scope,receive,send)
        headers=scope.get("headers",[])
        limit=MULTIPART_LIMIT if UPLOAD.fullmatch(scope["path"]) else JSON_LIMIT
        async def reject(status,message):
            await JSONResponse({"detail":message},status_code=status,headers={"Cache-Control":"no-store"})(scope,receive,send)
        lengths=[v for k,v in headers if k.lower()==b"content-length"]
        if lengths:
            if len(lengths)!=1 or not lengths[0].isdigit() or len(lengths[0])>16:
                return await reject(400,"Invalid Content-Length")
            if int(lengths[0])>limit:
                return await reject(413,"Request body too large")
        data=bytearray()
        try:
            with fail_after(30):
                while True:
                    message=await receive()
                    if message["type"]=="http.disconnect":return
                    chunk=message.get("body",b"")
                    if len(data)+len(chunk)>limit:
                        return await reject(413,"Request body too large")
                    data.extend(chunk)
                    if not message.get("more_body",False):break
        except TimeoutError:
            return await reject(408,"Request body timed out")
        delivered=False
        async def replay():
            nonlocal delivered
            if not delivered:
                delivered=True
                return {"type":"http.request","body":bytes(data),"more_body":False}
            return await receive()
        await self.app(scope,replay,send)
