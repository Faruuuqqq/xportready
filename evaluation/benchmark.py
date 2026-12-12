"""Offline retrieval smoke benchmark; not an independent legal or LLM evaluation."""
import argparse
import json
from time import perf_counter
from pathlib import Path
from app.main import retrieve, SOURCES
from app.vector_search import select_evidence, requested_mode


def evaluate(cases, top_k=3, retrieval=None):
    retrieval = retrieval or (lambda q: retrieve(q, {}, top_k))
    latencies = []
    recalls, reciprocal_ranks, abstentions, rows = [], [], [], []
    for case in cases:
        expected = set(case['expected'])
        started = perf_counter()
        retrieved = [hit['id'] for hit in retrieval(case['question'])]
        latencies.append((perf_counter()-started)*1000)
        if expected:
            recall = len(expected.intersection(retrieved)) / len(expected)
            rr = next((1 / rank for rank, source in enumerate(retrieved, 1) if source in expected), 0)
            recalls.append(recall)
            reciprocal_ranks.append(rr)
            passed = recall == 1
        else:
            passed = not retrieved
            abstentions.append(passed)
        rows.append({'question':case['question'], 'expected':case['expected'], 'retrieved':retrieved, 'passed':passed})
    return {
        'top_k':top_k,
        'cases':len(cases),
        'answerable':len(recalls),
        'unanswerable':len(abstentions),
        'mean_recall':sum(recalls)/len(recalls) if recalls else None,
        'mrr':sum(reciprocal_ranks)/len(reciprocal_ranks) if reciprocal_ranks else None,
        'abstention_accuracy':sum(abstentions)/len(abstentions) if abstentions else None,
        'mean_retrieval_ms':sum(latencies)/len(latencies) if latencies else None,
        'rows':rows,
    }


if __name__ == '__main__':
    cases = json.loads(Path(__file__).with_name('cases.json').read_text(encoding='utf-8'))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["lexical","hybrid"], default="lexical")
    parser.add_argument("--top-k", type=int, default=3, choices=range(1,11))
    args = parser.parse_args()
    if args.mode == "hybrid" and requested_mode() != "hybrid":
        parser.error("Set XPORTREADY_RETRIEVAL=hybrid before running the hybrid benchmark")

    def hybrid(q):
        hits, mode = select_evidence(q, SOURCES, lambda:retrieve(q, {}, args.top_k), args.top_k)
        if mode != "hybrid":
            raise RuntimeError("Hybrid benchmark refused lexical fallback; check index and model")
        return hits

    result = evaluate(cases, args.top_k, hybrid if args.mode == "hybrid" else None)
    result["retrieval_mode"] = args.mode
    print(json.dumps(result, ensure_ascii=False, indent=2))
