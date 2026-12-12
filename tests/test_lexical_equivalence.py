from sklearn.metrics.pairwise import cosine_similarity
from app.main import VECTORIZER,MATRIX,retrieve,SOURCES

def test_normalized_sparse_dot_matches_cosine():
    import numpy as np
    for q in ("invoice packing list","kopi roasted","HS code 0901.11","xyzzy","food safety",""):
        vector=VECTORIZER.transform([q])
        assert np.allclose((vector @ MATRIX.T).toarray(),cosine_similarity(vector,MATRIX),atol=1e-12)

def test_retrieval_respects_eligible_sources():
    hits=retrieve("invoice packing list",{},eligible_ids={"ID-DOC-01"})
    assert [s["id"] for s in hits]==["ID-DOC-01"]
