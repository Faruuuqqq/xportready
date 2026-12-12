# Architecture decision records

These records document existing implementation decisions, not a claim of decisions made at a particular historical date.

| Decision | Rationale | Consequences |
|---|---|---|
| ADR-001 Modular FastAPI + Next.js | Separate interactive UI and backend without unnecessary microservices | Deploy independently where useful; retain domain boundaries |
| ADR-002 PostgreSQL + JSONB + pgvector | Transactional authorization, job state and evolving project payload | Flexible schema; relational analytics over payload need care |
| ADR-003 Celery / Redis and private originals | Isolate long-running OCR from API; preserve uploaded evidence | Fenced attempts and manual recovery; no outbox or exactly-once |
| ADR-004 Lexical default, optional learned retrieval | Measured small corpus favors lexical ranking and latency | Reevaluate when corpus grows; learned modes remain opt-in |
| ADR-005 Bounded agents and human review | Limit authority and expose uncertainty | Cannot certify export readiness; structural citations are not factual validation |
| ADR-006 Membership-scoped queries | Enforce tenant isolation server-side | Every protected operation must preserve scoping; no database RLS |
| ADR-007 Metadata-only telemetry | Avoid exposing prompts, identities or documents in traces | Less detailed AI debugging; external ingestion optional |
| ADR-008 Static public tour + authenticated workspace | Free demonstration without exposing mutable backend or paid AI | Public tour explicitly simulated; full workflow runs separately |
| ADR-009 Portable staging and local Kind | Demonstrate infrastructure without committing to paid cloud | Production identity, backups, ingress, advisory review remain |
| ADR-010 Pure ASGI middleware | Reduce layered HTTP middleware overhead while preserving context | Verify principal isolation and repeated load; no production SLO claim |

See [architecture](../architecture.md), [evaluation](../evaluation.md), [performance](../performance.md) and [recovery](../recovery.md).
