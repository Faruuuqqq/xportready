"""Offline retrieval smoke benchmark; not an independent legal or LLM evaluation."""
import json
from pathlib import Path
from app.main import retrieve


def evaluate(cases, top_k=3):
    recalls, reciprocal_ranks, abstentions, rows = [], [], [], []
    for case in cases:
        expected = set(case['expected'])
        retrieved = [hit['id'] for hit in retrieve(case['question'], {}, top_k)]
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
        'rows':rows,
    }


if __name__ == '__main__':
    cases = json.loads(Path(__file__).with_name('cases.json').read_text(encoding='utf-8'))
    print(json.dumps(evaluate(cases), ensure_ascii=False, indent=2))
