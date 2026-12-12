"""Reproducible corpus-relative retrieval evaluation, not legal accuracy validation."""
import argparse
import hashlib
import json
import math
import os
import statistics
from datetime import date
from pathlib import Path
from time import perf_counter
from app.main import SOURCES,retrieve
from app import vector_search as vs,regulatory_search as rs

ROOT=Path(__file__).parent

def score(expected,retrieved,k):
    retrieved=list(dict.fromkeys(retrieved))[:k]
    expected=set(expected)
    if not expected:
        return {"correct_abstention":not retrieved}
    relevance=[int(s in expected) for s in retrieved]
    dcg=sum(v/math.log2(i+2) for i,v in enumerate(relevance))
    ideal=sum(1/math.log2(i+2) for i in range(min(k,len(expected))))
    return {"recall":sum(relevance)/len(expected),
            "precision":sum(relevance)/k,
            "rr":next((1/(i+1) for i,v in enumerate(relevance) if v),0),
            "ndcg":dcg/ideal,"answered":bool(retrieved)}

def evaluate(cases,mode="lexical",k=3,runner=None):
    if mode not in {"lexical","semantic","hybrid","hybrid-rerank"}:raise ValueError("Invalid mode")
    if k<1:raise ValueError("Invalid k")
    if not cases:raise ValueError("Empty dataset")
    known={s["id"] for s in SOURCES}
    rows=[]
    for case in cases:
        if not set(case["expected"])<=known:raise ValueError("Unknown gold source")
        filters=dict(case.get("filters",{}))
        if filters.get("as_of"):filters["as_of"]=date.fromisoformat(filters["as_of"])
        project={"origin":"ID","destination":"JP","product":"coffee",**case.get("project",{})}
        eligible={s["id"] for s in SOURCES if rs.eligibility(s,project,**filters)}
        if not set(case["expected"])<=eligible:raise ValueError("Gold source excluded by scope")
        started=perf_counter()
        if runner is not None:
            hits,actual=runner(case,project,filters,k)
        elif not eligible:
            hits,actual=[],"filtered_empty"
        elif mode=="semantic":
            ids=vs.dense_search(vs.embed([case["question"]])[0],SOURCES,limit=k,eligible_ids=eligible)
            hits=[{"id":sid} for sid,_ in ids];actual="semantic"
        else:
            hits,retrieval,meta=rs.search(case["question"],project,SOURCES,retrieve,top_k=k,**filters)
            if mode=="hybrid-rerank":
                if retrieval!="hybrid" or meta["reranking"] not in {"cross_encoder","no_candidates"}:
                    raise RuntimeError("Requested hybrid-rerank unavailable; refusing fallback")
                actual=mode
            else:actual=retrieval
        if actual!=mode and not (actual=="filtered_empty" and not eligible):
            raise RuntimeError("Requested "+mode+" but received "+actual)
        ids=[h["id"] for h in hits]
        if not set(ids)<=eligible:raise RuntimeError("Out-of-scope result")
        rows.append({"id":case["id"],"category":case["category"],"expected":case["expected"],
            "retrieved":ids,"actual_mode":actual,"latency_ms":(perf_counter()-started)*1000,
            **score(case["expected"],ids,k)})
    positive=[r for r in rows if r["expected"]]
    negative=[r for r in rows if not r["expected"]]
    def avg(group,key):return statistics.mean(r[key] for r in group) if group else None
    times=sorted(r["latency_ms"] for r in rows)
    return {"mode":mode,"k":k,"case_count":len(rows),"answerable":len(positive),"unanswerable":len(negative),
        "recall_at_k":avg(positive,"recall"),"precision_at_k":avg(positive,"precision"),
        "mrr":avg(positive,"rr"),"ndcg_at_k":avg(positive,"ndcg"),
        "answerable_coverage":avg(positive,"answered"),"abstention_accuracy":avg(negative,"correct_abstention"),
        "p50_ms":statistics.median(times),"p95_ms":times[math.ceil(.95*len(times))-1],
        "corpus_sha256":vs.corpus_hash(SOURCES),"dataset_sha256":hashlib.sha256(json.dumps(cases,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),
        "rows":rows,"limitations":"Author-labeled corpus-relative cases, not independent expert judgments. Latency includes first-call model startup. No LLM factuality claim."}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode",choices=["lexical","semantic","hybrid","hybrid-rerank"],default="lexical")
    parser.add_argument("--top-k",type=int,choices=range(1,11),default=3)
    parser.add_argument("--output",type=Path)
    parser.add_argument("--dataset",type=Path,default=ROOT/"quality_cases.json")
    args=parser.parse_args()
    os.environ["XPORTREADY_RETRIEVAL"]="hybrid" if args.mode.startswith("hybrid") else "lexical"
    os.environ["XPORTREADY_RERANK"]="true" if args.mode=="hybrid-rerank" else "false"
    cases=json.loads(args.dataset.read_text())
    result=evaluate(cases,args.mode,args.top_k)
    output=json.dumps(result,ensure_ascii=False,indent=2)
    if args.output:args.output.write_text(output+"\n")
    print(output)

if __name__=="__main__":main()
