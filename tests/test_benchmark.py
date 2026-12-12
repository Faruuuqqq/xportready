from evaluation.benchmark import evaluate

def test_retrieval_metrics_with_controlled_results():
    cases = [
        {"question":"a","expected":["s1","s2"]},
        {"question":"b","expected":["s3"]},
        {"question":"unknown","expected":[]}
    ]
    outputs = {"a":[{"id":"s2"}],"b":[{"id":"other"},{"id":"s3"}],"unknown":[]}
    r = evaluate(cases,retrieval=lambda q:outputs[q])
    assert r["mean_recall"] == 0.75
    assert r["mrr"] == 0.75
    assert r["abstention_accuracy"] == 1.0
    assert r["mean_retrieval_ms"] >= 0
