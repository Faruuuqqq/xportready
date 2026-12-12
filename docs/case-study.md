# Engineering case study

## Product context

XportReady is scoped to coffee shipments from Indonesia to Japan. Rather than claim legal readiness, it surfaces evidence, checklist gaps, cross-document inconsistencies and review history. The project deliberately uses curated summaries and synthetic documents because real exporter records and independent regulatory validation are not available.

## Key engineering decisions

| Decision | Trade-off |
|---|---|
| Modular FastAPI backend and Next.js | Simple deployment while retaining domain boundaries |
| PostgreSQL as authoritative state | Consistent updates and role-scoped queries; JSONB simplifies evolving project data but limits relational analytics |
| Celery/Redis plus explicit review | Separate OCR from interactive requests; queued/running crash recovery may require manual retry |
| Private original storage + checksums | Preserves evidence integrity; retention, malware scanning and coordinated S3 backups still needed |
| Lexical retrieval as default | Faster on measured small corpus; learned hybrid and rerank available for future larger corpus |
| Controlled LangGraph workflows | Traceable tools and human review; not unrestricted autonomous legal decision making |
| Organization membership predicates | Backend isolation instead of frontend-only roles; verified email identity remains pending |
| Metadata-only telemetry | Operational visibility without exporting prompts/documents; no live token or factuality analytics |

## Evaluation and reliability

See [RAG evaluation](evaluation.md) for corpus-relative metrics, [performance investigation](performance.md) for raw benchmark conditions and failed thresholds, and [recovery](recovery.md) for the logical backup drill. The 50/100 VU latency failures are a useful example of why throughput, latency and business correctness must be measured separately. The next investigation should instrument DB pool waits and event-loop lag and compare deployment settings under controlled workloads.

## What a demo proves

A reproducible local prototype can ingest synthetic invoice and packing documents, expose contradictory weights, retrieve scoped evidence, reject selected out-of-coverage questions, generate a reviewable assessment and isolate organization access. Automated tests verify representative authorization, processing and restore flows. These results do not establish regulatory correctness, commercial adoption, capacity at scale or production security.

## Interview talking points

- Why retrieval relevance and answer factuality are different.
- Why a small corpus can favor TF-IDF over embeddings.
- How stale job attempts are fenced and why users review results explicitly.
- How access revocation is enforced on project and original-file queries.
- How to reason about latency saturation when throughput plateaus.
- Why cloud deployment and external AI credentials are explicit opt-ins.
