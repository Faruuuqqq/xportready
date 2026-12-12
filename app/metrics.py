"""Low-cardinality, content-free API and RAG instrumentation."""
import os
from contextlib import asynccontextmanager
from time import perf_counter
from prometheus_client import Counter,Histogram,start_http_server
from app import tracing

HTTP=Counter("xportready_http_requests","HTTP responses",["method","route","status"])
HTTP_TIME=Histogram("xportready_http_duration_seconds","HTTP response latency",["method","route"],
    buckets=(.005,.01,.025,.05,.1,.25,.5,1,2.5,5,10,30))
RETRIEVAL=Counter("xportready_rag_retrieval","Retrieval outcomes",["mode","rerank","outcome"])
RETRIEVAL_TIME=Histogram("xportready_rag_retrieval_duration_seconds","Retrieval latency",["mode"],
    buckets=(.005,.01,.05,.1,.25,.5,1,2.5,5,10,30,60))
ANSWERS=Counter("xportready_advisor_answers","Advisor answer modes",["mode"])
CITATIONS=Counter("xportready_citation_validation","Provider citation check results",["outcome"])

@asynccontextmanager
async def lifespan(app):
    server=None
    if os.getenv("XPORTREADY_METRICS_ENABLED","false")=="true":
        server,_=start_http_server(int(os.getenv("XPORTREADY_METRICS_PORT","9100")),addr="0.0.0.0")
    try:
        tracing.start()
        yield
    finally:
        tracing.stop()
        if server:
            server.shutdown()
            server.server_close()

async def instrument_http(request,call_next):
    started=perf_counter()
    status=500
    try:
        response=await call_next(request)
        status=response.status_code
        return response
    finally:
        method=request.method if request.method in {"GET","POST","PATCH","PUT","DELETE","HEAD","OPTIONS"} else "OTHER"
        route=getattr(request.scope.get("route"),"path",None) or "unmatched"
        HTTP.labels(method,route,str(status)).inc()
        HTTP_TIME.labels(method,route).observe(perf_counter()-started)

def record_retrieval(mode,rerank,hits,seconds):
    mode=mode if mode in {"lexical","hybrid","lexical_fallback","filtered_empty"} else "other"
    rerank=rerank if rerank in {"disabled","cross_encoder","fallback","no_candidates"} else "other"
    tracing.outcome('retrieval.mode',mode)
    tracing.outcome('retrieval.rerank',rerank)
    RETRIEVAL.labels(mode,rerank,"evidence" if hits else "empty").inc()
    RETRIEVAL_TIME.labels(mode).observe(seconds)

def answer(mode):
    tracing.outcome('advisor.mode',mode)
    ANSWERS.labels(mode if mode in {"llm","extractive","abstain"} else "other").inc()
