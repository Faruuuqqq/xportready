"""Offline end-to-end advisor mode evaluation, not factuality scoring."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from fastapi.testclient import TestClient
from app.main import app,SOURCES
from app.vector_search import corpus_hash

def evaluate(cases,client):
    rows=[]
    for case in cases:
        payload={"name":"Synthetic evaluation","weight_kg":5,**{k:v for k,v in case.get("project",{}).items() if k in {"roast","decaf","dried","purpose"}}}
        project=client.post("/api/projects",json=payload)
        project.raise_for_status()
        r=client.post("/api/projects/"+project.json()["id"]+"/advisor",json={"question":case["question"],**case.get("filters",{})})
        r.raise_for_status()
        value=r.json()
        rows.append({"id":case["id"],"expected_answerable":bool(case["expected"]),
                     "mode":value["mode"],"policy_reason":value["provenance"].get("evidence_policy"),
                     "sources":[s["id"] for s in value["sources"]]})
    positives=[r for r in rows if r["expected_answerable"]]
    negatives=[r for r in rows if not r["expected_answerable"]]
    def rate(group,predicate):return sum(predicate(r) for r in group)/len(group) if group else None
    return {"case_count":len(rows),"answerable":len(positives),"unanswerable":len(negatives),
        "answerable_non_abstention":rate(positives,lambda r:r["mode"]!="abstain"),
        "negative_abstention":rate(negatives,lambda r:r["mode"]=="abstain"),
        "corpus_sha256":corpus_hash(SOURCES),
        "dataset_sha256":hashlib.sha256(json.dumps(cases,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),
        "rows":rows,"limitations":"Offline mode decision only. Extractive non-abstention does not establish a correct answer. Cases and policy share authorship; not independent evaluation."}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset",type=Path,default=Path(__file__).with_name("quality_cases_v2.json"))
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    # Use a disposable local store and never invoke a paid provider.
    os.environ.pop("DATABASE_URL",None)
    os.environ.pop("GEMINI_API_KEY",None)
    os.environ.update(XPORTREADY_AUTH="local",XPORTREADY_RETRIEVAL="lexical",
                      XPORTREADY_RERANK="false",XPORTREADY_METRICS_ENABLED="false",XPORTREADY_TRACING_ENABLED="false")
    with TemporaryDirectory() as directory:
        os.environ["EXPORTREADY_DB"]=str(Path(directory)/"evaluation.db")
        with TestClient(app) as client:
            result=evaluate(json.loads(args.dataset.read_text()),client)
    output=json.dumps(result,ensure_ascii=False,indent=2)
    if args.output:args.output.write_text(output+"\n")
    print(output)

if __name__=="__main__":main()
