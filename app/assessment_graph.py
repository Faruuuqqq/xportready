"""Bounded LangGraph assessment workflow. No autonomous legal clearance or external actions."""
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from app.regulatory_search import eligibility
from app import tracing

class AssessmentState(TypedDict,total=False):
    project:dict
    sources:list
    findings:list
    evidence:list
    gaps:list
    trace:list
    report:dict

def collect_evidence(state:AssessmentState):
    p=state["project"]
    sources={s["id"]:s for s in state["sources"] if eligibility(s,p)}
    refs=list(dict.fromkeys(r["source"] for r in p["requirements"]))
    return {"evidence":[sources[sid] for sid in refs if sid in sources],
            "trace":["collect_curated_evidence"]}

def assess_gaps(state:AssessmentState):
    p=state["project"]
    available={s["id"] for s in state["evidence"]}
    gaps=[]
    for r in p["requirements"]:
        missing=r["source"] not in available
        if missing or r["status"]!="documented":
            gaps.append({"type":"requirement","id":r["id"],"label":r["label"],
                         "severity":"critical" if r.get("critical") else "review",
                         "reason":"Sumber tidak tersedia" if missing else "Persyaratan belum ditandai terdokumentasi",
                         "source_ids":[r["source"]] if not missing else [],"owner":r["owner"]})
    for i,f in enumerate(state["findings"]):
        if f["severity"]!="match":
            gaps.append({"type":"document","id":f"document-{i}","label":f["field"],
                         "severity":"critical" if f["severity"]=="mismatch" else "review",
                         "reason":f["message"],"source_ids":[],"owner":"Eksportir"})
    # Never turn a user-checked item into proof of legal compliance.
    gaps.append({"type":"verification","id":"official-review","label":"Konfirmasi aturan terkini",
                 "severity":"review","reason":"Corpus ringkasan terbatas; status dokumentasi bukan konfirmasi otoritas.",
                 "source_ids":[],"owner":"Eksportir & importir"})
    return {"gaps":gaps,"trace":state["trace"]+["evaluate_deterministic_gaps"]}

def build_report(state:AssessmentState):
    gaps=state["gaps"]
    p=state["project"]
    evidence=state["evidence"]
    report={"project_name":p["name"],"hs_code_candidate":p["hs_code"],
            "documentation_progress":round(100*sum(r["status"]=="documented" for r in p["requirements"])/max(1,len(p["requirements"]))),
            "critical_gaps":sum(g["severity"]=="critical" for g in gaps),
            "gaps":gaps,
            "evidence":[{k:s.get(k) for k in ("id","authority","title","url","checked_on","version","review_status")} for s in evidence],
            "notice":"Draf pendukung persiapan ekspor. Review manusia mengakui laporan, bukan memberikan sertifikasi atau izin ekspor.",
            "workflow_engine":"langgraph","generation_mode":"deterministic"}
    return {"report":report,"trace":state["trace"]+["assemble_reviewable_report"]}

builder=StateGraph(AssessmentState)
builder.add_node("collect",collect_evidence)
builder.add_node("assess",assess_gaps)
builder.add_node("report",build_report)
builder.add_edge(START,"collect")
builder.add_edge("collect","assess")
builder.add_edge("assess","report")
builder.add_edge("report",END)
graph=builder.compile()

@tracing.operation('assessment.run')
def run(project,sources,findings):
    state=graph.invoke({"project":project,"sources":sources,"findings":findings})
    return {**state["report"],"trace":state["trace"]}
