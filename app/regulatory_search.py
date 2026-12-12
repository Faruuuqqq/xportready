"""Scope-aware retrieval and optional multilingual cross-encoder reranking.

Unknown effective dates are never treated as verified legal applicability.
The corpus contains curated guidance summaries, not authoritative legal decisions.
"""
from datetime import date
from functools import lru_cache
import logging
import math
import os
from time import perf_counter
from app import metrics,tracing

from app import vector_search

LOGGER=logging.getLogger(__name__)
RERANK_MODEL="cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"


def eligibility(source, project, jurisdiction=None, topic=None, as_of=None):
    if jurisdiction and source.get("jurisdiction")!=jurisdiction:
        return False
    if topic and source.get("topic")!=topic:
        return False
    scope=source.get("scope",{})
    for key in ("origin","destination","product"):
        value=project.get(key,"coffee" if key=="product" else None)
        if value is not None and scope.get(key) is not None and scope[key]!=value:
            return False
    # Optional restrictions must be explicit and curated, never inferred from wording.
    if source.get("roast_types") and project.get("roast") not in source["roast_types"]:
        return False
    if source.get("hs_codes") and project.get("hs_code") not in source["hs_codes"]:
        return False
    if source.get("review_status") in {"withdrawn","draft","superseded"} and as_of is None:
        return False
    if as_of is not None:
        if source.get("review_status")!="verified_effectivity":
            return False
        try:
            begin=date.fromisoformat(source["effective_from"])
            end=date.fromisoformat(source["effective_until"]) if source.get("effective_until") else None
        except (KeyError,TypeError,ValueError):
            return False
        if as_of<begin or (end is not None and as_of>=end):
            return False
    return True


@lru_cache(maxsize=1)
def reranker():
    from sentence_transformers import CrossEncoder
    return CrossEncoder(RERANK_MODEL,device="cpu",max_length=512,trust_remote_code=False)


def score_pairs(pairs):
    return reranker().predict(pairs,show_progress_bar=False).tolist()


def rank_candidates(question, candidates, top_k, scorer=score_pairs):
    if not candidates:
        return []
    pairs=[(question,s["title"]+"\n"+s["text"]) for s in candidates]
    scores=list(scorer(pairs))
    if len(scores)!=len(candidates) or not all(math.isfinite(float(s)) for s in scores):
        raise ValueError("Invalid reranker scores")
    ranked=sorted(zip(candidates,scores),key=lambda item:(-float(item[1]),item[0]["id"]))
    return [{**s,"rerank_score":round(float(score),6)} for s,score in ranked[:top_k]]


@tracing.operation('rag.retrieve')
def search(question,project,sources,lexical,*,jurisdiction=None,topic=None,as_of=None,top_k=3):
    started=perf_counter()
    eligible={s["id"] for s in sources if eligibility(s,project,jurisdiction,topic,as_of)}
    candidate_k=min(10,max(top_k,len(eligible))) if os.getenv("XPORTREADY_RERANK","false")=="true" else top_k
    hits,mode=vector_search.select_evidence(question,sources,
        lambda:lexical(question,project,candidate_k,eligible_ids=eligible),
        candidate_k,eligible_ids=eligible)
    rerank_mode="disabled"
    if os.getenv("XPORTREADY_RERANK","false")=="true" and hits:
        try:
            hits=rank_candidates(question,hits,top_k)
            rerank_mode="cross_encoder"
        except (ImportError,OSError,RuntimeError,ValueError,TypeError) as exc:
            LOGGER.warning("Reranker unavailable (%s); preserving retrieval order",type(exc).__name__)
            rerank_mode="fallback"
    elif os.getenv("XPORTREADY_RERANK","false")=="true":
        rerank_mode="no_candidates"
    metrics.record_retrieval(mode,rerank_mode,hits,perf_counter()-started)
    return hits[:top_k],mode,{
        "jurisdiction":jurisdiction,"topic":topic,"as_of":as_of.isoformat() if as_of else None,
        "eligible_sources":len(eligible),"corpus_sources":len(sources),"reranking":rerank_mode,
        "effectivity_verified":bool(as_of is not None and hits),
        "notice":"Unknown legal effective dates are excluded from explicit as-of queries. Without a date, results are guidance only."
    }
