import pytest
from evaluation.quality import score,evaluate

def test_rank_metrics():
    result=score(["a","b"],["z","a","b"],3)
    assert result["recall"]==1 and result["precision"]==pytest.approx(2/3)
    assert result["rr"]==.5 and 0<result["ndcg"]<1

def test_abstention_and_duplicates():
    assert score([],[],3)["correct_abstention"]
    assert not score([],["a"],3)["correct_abstention"]
    assert score(["a","b"],["a","a"],3)["recall"]==.5

def test_fallback_refused():
    cases=[{"id":"a","category":"test","question":"coffee","expected":["JP-HS-01"]}]
    with pytest.raises(RuntimeError,match="Requested hybrid"):
        evaluate(cases,"hybrid",runner=lambda *args:([],"lexical_fallback"))

def test_temporal_filter():
    cases=[{"id":"a","category":"temporal","question":"coffee","expected":[],"filters":{"as_of":"2020-01-01"}}]
    result=evaluate(cases)
    assert result["abstention_accuracy"]==1
    assert result["rows"][0]["actual_mode"]=="filtered_empty"
