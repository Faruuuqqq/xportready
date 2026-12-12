"""Opt-in learned multilingual vectors and reciprocal rank fusion.

The local lexical baseline remains the default. A missing or stale vector index
causes an explicitly labeled lexical fallback, never an ungrounded answer.
"""
import hashlib
import json
import logging
import math
import os
from functools import lru_cache

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app import storage

MODEL_ID = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
DIMENSION = 384
LOGGER = logging.getLogger(__name__)


def requested_mode():
    return "hybrid" if os.getenv("XPORTREADY_RETRIEVAL", "lexical") == "hybrid" else "lexical"


def corpus_hash(sources):
    canonical = json.dumps(sorted(sources, key=lambda s:s["id"]), sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@lru_cache(maxsize=1)
def model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(MODEL_ID, device="cpu", trust_remote_code=False)


def embed(texts):
    return model().encode(texts, normalize_embeddings=True, show_progress_bar=False).tolist()


def vector_literal(values):
    if len(values) != DIMENSION or not all(math.isfinite(float(x)) for x in values):
        raise ValueError("Invalid embedding dimension or non-finite value")
    if not any(float(x) != 0 for x in values):
        raise ValueError("Zero vector is invalid for cosine search")
    return "[" + ",".join(str(float(x)) for x in values) + "]"


def replace_index(sources, vectors):
    if len(sources) != len(vectors) or len({s["id"] for s in sources}) != len(sources):
        raise ValueError("Index requires exactly one vector per unique source")
    digest = corpus_hash(sources)
    rows = [{"id":s["id"],"hash":digest,"model":MODEL_ID,"v":vector_literal(v)} for s,v in zip(sources,vectors)]
    with storage.engine().begin() as conn:
        conn.execute(text("DELETE FROM regulation_vectors"))
        if rows:
            conn.execute(text("""
                INSERT INTO regulation_vectors(source_id,corpus_hash,model_id,embedding)
                VALUES (:id,:hash,:model,CAST(:v AS vector))
            """), rows)
    return digest


def dense_search(query_vector, sources, limit=10, minimum_similarity=0.55, eligible_ids=None):
    digest = corpus_hash(sources)
    params = {"hash":digest,"model":MODEL_ID,"q":vector_literal(query_vector),"limit":max(1,min(int(limit),50))}
    params["eligible"] = list(eligible_ids) if eligible_ids is not None else [s["id"] for s in sources]
    if not params["eligible"]:
        return []
    with storage.engine().connect() as conn:
        with conn.begin():
            # Ensure index freshness and query see a consistent snapshot.
            conn.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"))
            count = conn.execute(text("""
                SELECT count(*) FROM regulation_vectors WHERE corpus_hash=:hash AND model_id=:model
            """), params).scalar_one()
            if count != len(sources):
                raise RuntimeError("Vector index is absent or stale; reindex the curated corpus")
            rows = conn.execute(text("""
                SELECT source_id, 1 - (embedding <=> CAST(:q AS vector)) AS similarity
                FROM regulation_vectors WHERE corpus_hash=:hash AND model_id=:model
                AND source_id = ANY(CAST(:eligible AS text[]))
                ORDER BY embedding <=> CAST(:q AS vector), source_id
                LIMIT :limit
            """), params).mappings().all()
    return [(r["source_id"],float(r["similarity"])) for r in rows if r["similarity"] >= minimum_similarity]


def fuse(lexical_ids, dense_ids, top_k=3, constant=60):
    scores = {}
    for ranks in (lexical_ids,dense_ids):
        for rank, sid in enumerate(dict.fromkeys(ranks),1):
            scores[sid] = scores.get(sid,0.0) + 1.0/(constant+rank)
    return sorted(scores.items(),key=lambda item:(-item[1],item[0]))[:top_k]


def select_evidence(question, sources, lexical, top_k=3, eligible_ids=None):
    hits = lexical()
    if eligible_ids is not None:
        hits = [h for h in hits if h['id'] in eligible_ids]
        if not eligible_ids:
            return [], 'filtered_empty'
    if requested_mode() == "lexical":
        return hits, "lexical"
    if storage.backend_name() != "postgresql":
        return hits, "lexical_fallback"
    try:
        dense = dense_search(embed([question])[0],sources,eligible_ids=eligible_ids)
        indexed = {s["id"]:s for s in sources}
        ranked = fuse([h["id"] for h in hits],[sid for sid,_ in dense],top_k)
        return [{**indexed[sid],"score":round(score,6),"score_type":"rrf"} for sid,score in ranked], "hybrid"
    except (ImportError, OSError, ValueError, RuntimeError, SQLAlchemyError) as exc:
        LOGGER.warning("Hybrid retrieval unavailable (%s); lexical fallback",type(exc).__name__)
        return hits, "lexical_fallback"
