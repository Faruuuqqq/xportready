# XportReady

**Evidence-first export intelligence for Indonesian coffee exporters targeting Japan.**

A full-stack portfolio prototype for export preparation, document review, grounded regulatory research and collaborative compliance workflows. It is **not** legal advice, a customs clearance service or regulatory certification.

[Engineering case study](docs/case-study.md) · [Evaluation results](docs/evaluation.md) · [Performance investigation](docs/performance.md) · [Release checklist](docs/release-checklist.md)

## Problem and solution

Small exporters must assemble shipment documents, interpret requirements across jurisdictions, and coordinate with importers. XportReady organizes that work into one scoped workspace. It provides candidate HS classifications, a contextual checklist, evidence-based research, field-level document extraction, discrepancy detection and explicit human review. The initial corridor is Indonesia → Japan, green or roasted coffee.

## What is implemented

| Capability | Implementation |
|---|---|
| Export preparation | Contextual checklist, HS candidates, JSON reports |
| Evidence retrieval | 11 curated official-source summaries, lexical default, optional multilingual pgvector hybrid retrieval and cross-encoder reranking |
| AI advisor | Optional Gemini generation, citation guard, coverage-aware abstention, extractive fallback |
| Controlled workflows | LangGraph gap assessment, reviewable snapshots, read-only research tools |
| Document intelligence | PDF/TXT, optional Tesseract OCR, field provenance, invoice/packing consistency |
| Background processing | Celery/Redis, PostgreSQL job state, private S3-compatible SeaweedFS originals, fenced retries |
| Collaboration | Personal and organization projects, owner/admin/editor/viewer, audit events |
| Regulatory monitoring | Opt-in curated page snapshots, change detection, failure history and project review |
| Observability | Prometheus, Grafana, metadata-only OpenTelemetry and Jaeger |
| Deployment | Compose profiles, tested local Kind profile, validated opt-in AWS Terraform template |

## Architecture

```mermaid
flowchart TD
  UI[Next.js operator workspace] --> API[FastAPI]
  API --> PG[(PostgreSQL + pgvector)]
  API --> RAG[Scoped retrieval and evidence policy]
  RAG --> PG
  RAG -. opt-in .-> LLM[Gemini]
  API --> Q[Redis / Celery]
  Q --> W[Document worker]
  W --> PG
  API --> OBJ[Private S3-compatible storage]
  W --> OBJ
  B[Opt-in regulatory scheduler] --> Q
  Q --> M[Monitoring worker]
  M --> PG
  API --> MET[Prometheus / Grafana]
  API --> TR[OpenTelemetry / Jaeger]
```

## Quick start — local demo

Docker with Compose is recommended. Use synthetic accounts and documents.

```bash
git clone https://github.com/Faruuuqqq/xportready.git
cd xportready
docker compose -f compose.yaml -f compose.postgres.yaml -f compose.auth.yaml -f compose.frontend.yaml up --build
```

Open http://localhost:3000 and register a synthetic demo account. API documentation is available at http://localhost:8000/docs. Local HTTP cookies and demo credentials are not suitable for public deployment.

For asynchronous document processing, add `-f compose.jobs.yaml`. For learned retrieval, add `-f compose.hybrid.yaml -f compose.rerank.yaml` after the PostgreSQL overlay, before the auth/frontend overlays. For observability set a local Grafana admin password and add `-f compose.observability.yaml -f compose.tracing.yaml`. Monitoring live regulatory websites is disabled unless an operator explicitly enables approved sources.

See the [detailed configuration guide](docs/configuration.md) for all overlays, development commands, migration, operational boundaries and historical implementation notes. Optional model weights and full-profile combinations require separate verification.

## Demo workflow

1. Create a coffee export project (e.g. green coffee, 500 kg, Japan).
2. Review the HS candidate and contextual requirements.
3. Upload synthetic invoice and packing list with different net weights, e.g. 500 kg and 480 kg.
4. Review extracted fields and discrepancy findings. In async mode explicitly apply reviewed results.
5. Ask the advisor about required documents, then ask an unsupported numerical tariff question to see abstention.
6. Create a structured assessment, review its gaps, and inspect evidence references.
7. Create an organization and compare editor and viewer access.

## Measured engineering results

All numbers below are from synthetic GitHub Actions workloads, not production service guarantees.

| Evidence | Measured result |
|---|---|
| Retrieval evaluation V2 | 39 author-labeled cases, 11 summaries; lexical Recall@3 100% |
| Offline advisor decision | 14/17 negative abstentions; 22/22 answerable non-abstentions |
| 50 VU lexical load (ASGI experiment) | 424.56 req/s, p95 142.48 ms, zero HTTP/business failures |
| 100 VU lexical load (ASGI experiment) | 547.64 req/s, p95 292.38 ms; repeat 344.20 ms (failed) |
| 20 VU / 120-second short soak | 27,830 requests, p95 66.82 ms, zero failures |
| 20 VU authenticated workload (ASGI experiment) | 5,470 requests, p95 86.85 ms, zero validation failures |
| Recovery | Logical database + local originals restore; real Celery interruption and manual retry verified |
| Infrastructure | Local Compose observability and Kind rollout passed; Terraform init/fmt/validate passed |

Sources: [learned-model evaluation](https://github.com/Faruuuqqq/xportready/actions/runs/48952243253), [advisor evaluation](https://github.com/Faruuuqqq/xportready/actions/runs/48952243256), [advanced load run](https://github.com/Faruuuqqq/xportready/actions/runs/48953654388), [recovery test](https://github.com/Faruuuqqq/xportready/actions/runs/48953545732), [infrastructure checks](https://github.com/Faruuuqqq/xportready/actions/runs/48952936563).

Retrieval recall is not factual accuracy. The author-labeled dataset is small; semantic retrieval improved abstention at the cost of recall. Hybrid/reranking did not outperform lexical ranking on this corpus. High-load latency improved after middleware changes, but 100 VU is not consistently below the target across shared runners. See the [performance investigation](docs/performance.md). The new 20-case challenge set scored only 37.5% negative abstention, exposing policy generalization limits.

## Engineering stack

Python / FastAPI / SQLAlchemy / Alembic · Next.js / React / TypeScript · PostgreSQL / pgvector · Redis / Celery / S3-compatible storage · TF-IDF / Sentence Transformers / RRF / LangGraph / optional Gemini · Docker / Kubernetes / Terraform · Prometheus / Grafana / OpenTelemetry / Jaeger · Pytest / Playwright / k6 / GitHub Actions.

## Validation and status

- [CI workflows](.github/workflows/)
- [Evaluation protocol and results](docs/evaluation.md)
- [Performance investigation](docs/performance.md)
- [Recovery drills](docs/recovery.md)
- [Local Kubernetes](infrastructure/kubernetes/README.md)
- [AWS demo Terraform](infrastructure/terraform/aws-demo/README.md)

**Release candidate, not production-ready.** Live Gemini and Langfuse ingestion, independent legal and factuality review, verified email identity, malware scanning, production backup policies, optional dependency locks, image scan review, long-running load/fault tests and a public deployment remain outstanding. No paid cloud resources have been provisioned. Use only synthetic data.

Additional evaluation: a 20-case frozen developer-authored challenge set evaluates the unchanged advisor policy on new questions. Results are reported separately from the original 39-case development set. See [evaluation protocol](docs/evaluation.md) and [supply chain checks](docs/supply-chain.md).

Base Python dependencies now have a version-constrained resolution and frontend npm dependencies have a committed lockfile; see [supply chain verification](docs/supply-chain.md). Full optional-model/OCR locks and image digest pinning remain outstanding.

The recovery integration suite also includes a dedicated live worker interruption drill with manual retry and an accelerated stale-job clock; see [recovery](docs/recovery.md).

The visual workspace now groups navigation by Preparation, Intelligence and Administration, applies a consistent enterprise palette and metric hierarchy, and captures real synthetic demo screenshots through Playwright. Download `synthetic-product-screenshots` from a successful frontend workflow; screenshots are CI artifacts, not design mockups or a deployed product URL.

[Unreleased changelog](CHANGELOG.md) · [Demo walkthrough and actual screenshots](docs/demo-script.md) · [Current release gates](docs/release-checklist.md).

### Product UI v2

Visit `/welcome` for the product landing page, and `/` for the interactive workspace. The redesign retains the existing API and access controls, adds vector navigation icons, collapsible desktop navigation, a mobile navigation toggle, checklist filters, side-by-side extracted-field comparison, split advisor/evidence panels and agent step visualization. Landing page metrics are explicitly illustrative; workspace metrics are derived from API data. Browser verification and screenshot capture run in CI.

### One-click demo workspace

After opening `/` (sign in if authentication is enabled), use **Coba demo workspace**. It creates a new personal project in one backend write with synthetic 500 kg invoice and 480 kg packing-list parsed by the normal document parser. Invoice is marked documented and classification/packing require review. The workspace clearly labels the synthetic scenario. Subsequent clicks reopen the existing demo rather than creating more projects. The endpoint itself creates a fresh project per POST; it never overwrites existing projects. Authenticated demo projects and sample TXT downloads are account-scoped. Original fixture downloads are separate from async upload objects; use them to exercise OCR-free ingestion. Create a real assessment with the existing button in PostgreSQL mode; none is pre-approved or simulated. No external AI or monitoring requests occur during demo creation. Local SQLite mode is a shared local prototype, not public multi-user hosting.

### Public portfolio tour (no account)

`/demo` is a browser-only, resettable walkthrough, linked from `/welcome`. It uses a fixed synthetic shipment, local weight comparison, manual checklist and a curated evidence excerpt. It never calls backend API endpoints, sends questions to Gemini, creates a project or stores visitor data. This tour is explicitly a simulation, not live retrieval, OCR, LangGraph or regulatory assessment. The authenticated one-click demo in `/` remains the real backend workflow. Browser tests block every API request during the public tour.

The landing page and browser-only tour also support a [static portfolio export](docs/portfolio-hosting.md), with a manually triggered GitHub Pages publishing workflow. CI tests the built repository-subpath site without a running API. No site has been published by this change; enable Pages and explicitly run the workflow to publish.

For an alternative full-stack staging target, see [portable VPS staging](docs/staging-vps.md). The independent Compose profile uses Caddy TLS, private data services, secure cookies, disabled registration, operator-provisioned accounts and a loopback binding by default. CI tests the local TLS profile. No VPS or paid resource is provisioned. This is not a production deployment recipe.
