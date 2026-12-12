# Technical interview guide

**60-second pitch:** XportReady is a scoped export preparation prototype for Indonesian coffee exporters targeting Japan. It combines a FastAPI backend, PostgreSQL, async OCR jobs and evidence-linked regulatory research with a Next.js workspace. I evaluated four retrieval methods, tested organization-scoped authorization, recovery, and synthetic API load. The public browser-only tour is intentionally separate from the real backend. The project does not certify regulatory compliance.

| Question | Answer outline |
|---|---|
| Why RAG rather than plain prompting? | Retrieve scoped evidence and expose sources; explicit limitations; no guaranteed factuality. |
| Why TF-IDF default despite embeddings? | 11 summaries; lexical ranking and latency measured best; learned retrieval optional; compare on same corpus. |
| What does Recall@3 mean? | Proportion of target sources found among top 3; not answer accuracy. Challenge negative abstention was only 3/8. |
| Why Redis and Celery? | Move document processing off interactive API; PostgreSQL durable state; private originals; fenced attempts and review. |
| What happens if worker dies? | Job may remain running; manual retry after stale window; old attempt cannot overwrite new one. Tested actual process interruption with accelerated clock. |
| How is multi-tenancy enforced? | Current session and membership predicates on backend queries; role checks for writes; tests cover outsider and viewer denials. |
| Why ASGI middleware? | Reduce nested middleware overhead; retain context isolation, body limits, quota and response headers. |
| What performance did you achieve? | One 30 s 100-VU two-worker run: 759 req/s, p95 210 ms, zero HTTP/business failures; later runs missed 300 ms, no production SLO. |
| How did you test security? | Scoped authorization, origin validation, opaque hashed sessions, quotas and image scans; critical gate passed, High matches and identity verification remain. |
| How would you deploy? | Static demo on Pages; authenticated staging via Caddy and Docker; private DB/Redis; no production cloud provisioned. |
| What would you improve first? | Independent evaluation, stronger evidence sufficiency, verified identity, advisory triage and repeatable dedicated load tests. |

Practice demonstrating the mismatch, correcting the field, showing evidence and an abstention, then discussing a benchmark failure as well as a successful run. Only claim work you can explain and verify.
