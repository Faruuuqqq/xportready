import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from app import tracing

def test_metadata_only_spans(monkeypatch):
    provider=TracerProvider()
    exporter=InMemorySpanExporter()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    monkeypatch.setattr(tracing,"_provider",provider)
    @tracing.operation("advisor.request")
    def run(question):
        with tracing.span("rag.retrieve"):
            tracing.outcome("retrieval.mode","lexical")
            tracing.outcome("question",question)
            tracing.outcome("advisor.mode",question)
        raise ValueError(question)
    with pytest.raises(ValueError):run("PRIVATE-QUESTION")
    spans=exporter.get_finished_spans()
    assert len(spans)==2 and spans[0].parent.span_id==spans[1].context.span_id
    assert spans[0].attributes["xportready.retrieval.mode"]=="lexical"
    assert spans[1].status.status_code.name=="ERROR"
    assert all(not s.events and "PRIVATE" not in str(s.attributes) and "PRIVATE" not in str(s.status.description) for s in spans)
    provider.shutdown()

def test_export_opt_in(monkeypatch):
    monkeypatch.setenv("XPORTREADY_TRACING_ENABLED","false")
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT","http://external.example/v1/traces")
    tracing.start()
    assert tracing._provider is None
    monkeypatch.setenv("XPORTREADY_TRACING_ENABLED","true")
    with pytest.raises(RuntimeError,match="HTTPS"):tracing.start()
