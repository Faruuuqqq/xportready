"""Opt-in manual metadata-only tracing. Never auto-instrument prompt or document data."""
import os
from functools import wraps
from contextlib import contextmanager
from inspect import iscoroutinefunction
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.trace import Status,StatusCode
from opentelemetry.trace import get_current_span

_provider=None

def start():
    global _provider
    if os.getenv("XPORTREADY_TRACING_ENABLED","false")!="true":
        return
    endpoint=os.getenv("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT")
    if not endpoint:raise RuntimeError("Explicit OTLP trace endpoint required")
    from urllib.parse import urlsplit
    parsed=urlsplit(endpoint)
    if parsed.scheme!="https" and not (parsed.scheme=="http" and parsed.hostname in {"jaeger","localhost","127.0.0.1"}):
        raise RuntimeError("Remote trace export requires HTTPS")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise RuntimeError("Use exporter headers for credentials")
    provider=TracerProvider(resource=Resource.create({"service.name":"xportready-api","service.version":"0.9.0"}))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint,timeout=5)))
    _provider=provider

def stop():
    global _provider
    if _provider:
        provider,_provider=_provider,None
        provider.shutdown()

@contextmanager
def span(name):
    if _provider is None:
        yield
        return
    tracer=_provider.get_tracer("xportready")
    with tracer.start_as_current_span(name,record_exception=False,set_status_on_exception=False) as current:
        try:
            yield
        except BaseException:
            # Exception messages and stack traces can contain request contents.
            current.set_status(Status(StatusCode.ERROR))
            raise

def operation(name):
    def decorate(fn):
        if iscoroutinefunction(fn):
            @wraps(fn)
            async def wrapped(*args,**kwargs):
                with span(name):return await fn(*args,**kwargs)
        else:
            @wraps(fn)
            def wrapped(*args,**kwargs):
                with span(name):return fn(*args,**kwargs)
        return wrapped
    return decorate

def outcome(key,value):
    allowed={
        "retrieval.mode":{"lexical","hybrid","lexical_fallback","filtered_empty"},
        "retrieval.rerank":{"disabled","cross_encoder","fallback","no_candidates"},
        "advisor.mode":{"llm","extractive","abstain"},
        "agent.mode":{"local","local_fallback","gemini_tool_calling"},
        "citation.outcome":{"valid","empty","missing","unknown_reference","invalid_reference","uncited_paragraph","provider_abstention"}
    }
    if _provider is not None and key in allowed and value in allowed[key]:
        get_current_span().set_attribute("xportready."+key,value)
