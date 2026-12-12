"""One pure-ASGI pipeline: preserve auth, quota, headers and bounded labels."""
from time import perf_counter
from starlette.requests import Request
from starlette.datastructures import MutableHeaders
from app import auth,rate_limit,metrics,storage

class RequestPipeline:
    def __init__(self,app):
        self.app=app

    async def __call__(self,scope,receive,send):
        if scope["type"]!="http":
            return await self.app(scope,receive,send)
        started=perf_counter()
        status=500
        request=Request(scope,receive)
        path=request.url.path
        protected=auth.is_protected(path)
        token=None
        async def send_response(message):
            nonlocal status
            if message["type"]=="http.response.start":
                status=message["status"]
                headers=MutableHeaders(scope=message)
                rate_limit.apply_headers(headers)
                if protected:headers["Cache-Control"]="no-store"
            await send(message)
        try:
            blocked=None
            if request.method=="POST" and path.rstrip("/") in {"/api/auth/login","/api/auth/register"}:
                blocked=await rate_limit.enforce(request)
            if protected and blocked is None:
                owner,blocked=await auth.authorize(request)
                if blocked is None:
                    token=storage.current_owner.set(owner)
            if blocked is not None:
                await blocked(scope,receive,send_response)
            else:
                await self.app(scope,receive,send_response)
        finally:
            if token is not None:storage.current_owner.reset(token)
            metrics.record_http(scope,status,perf_counter()-started)
