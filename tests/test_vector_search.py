import os
import pytest
from app import vector_search as vs


def test_fusion_prefers_agreement():
    assert vs.fuse(["a","b"],["b","c"])[0][0] == "b"


def test_vector_validation():
    with pytest.raises(ValueError):
        vs.vector_literal([0.0]*384)
    with pytest.raises(ValueError):
        vs.vector_literal([float("nan")]*384)
    assert vs.vector_literal([1.0]*384).startswith("[1.0,")


def test_corpus_hash_order_independent():
    a,b = {"id":"a","text":"first"},{"id":"b","text":"second"}
    assert vs.corpus_hash([a,b]) == vs.corpus_hash([b,a])
    assert vs.corpus_hash([a]) != vs.corpus_hash([b])


def test_hybrid_fallback_without_postgres(monkeypatch):
    monkeypatch.setenv("XPORTREADY_RETRIEVAL","hybrid")
    monkeypatch.delenv("DATABASE_URL",raising=False)
    assert vs.select_evidence("query",[],lambda: [{"id":"a"}]) == ([{"id":"a"}],"lexical_fallback")


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"),reason="Requires dedicated migrated PostgreSQL test DB")
def test_real_vector_index(monkeypatch):
    monkeypatch.setenv("DATABASE_URL",os.environ["TEST_DATABASE_URL"])
    sources = [{"id":"a","text":"first"},{"id":"b","text":"second"}]
    a = [1.0]+[0.0]*383
    b = [0.0,1.0]+[0.0]*382
    vs.replace_index(sources,[a,b])
    assert vs.dense_search(a,sources) == [("a",1.0)]
    with pytest.raises(RuntimeError,match="stale"):
        vs.dense_search(a,[{"id":"a","text":"revised"}])
    monkeypatch.setenv("XPORTREADY_RETRIEVAL","hybrid")
    monkeypatch.setattr(vs,"embed",lambda texts:[a])
    hits,mode = vs.select_evidence("query",sources,lambda:[{"id":"b"}])
    assert mode=="hybrid"
    assert {h["id"] for h in hits} == {"a","b"}
