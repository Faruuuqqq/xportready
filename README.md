# XportReady

![XportReady — Export with clarity](docs/assets/banner.svg)

**Evidence-first export intelligence for Indonesian coffee exporters entering the Japanese market.**

![Application CI](https://github.com/Faruuuqqq/xportready/actions/workflows/ci.yml/badge.svg?branch=main)
![Static portfolio build](https://github.com/Faruuuqqq/xportready/actions/workflows/portfolio-pages.yml/badge.svg?branch=main)
![HTTPS staging](https://github.com/Faruuuqqq/xportready/actions/workflows/staging-check.yml/badge.svg?branch=main)

[Try locally](#quick-start) · [Product screenshots](https://github.com/Faruuuqqq/xportready/actions/runs/48958809276#artifacts) · [Engineering case study](docs/case-study.md) · [Evaluation](docs/evaluation.md)

XportReady brings shipment preparation, document intelligence and grounded regulatory research into a single collaborative workspace. Its initial scope is green and roasted coffee shipped from Indonesia to Japan. Built as a full-stack engineering portfolio project, it prioritizes traceable evidence, explicit uncertainty and human review over automated compliance claims.

> Release candidate for synthetic-data demonstrations. Not legal advice, customs clearance or regulatory certification. Public full-stack hosting and live Gemini verification are pending.

## Product preview

![Actual synthetic demo overview](docs/assets/screenshots/07-demo-overview.png)

[View full screenshot gallery](docs/gallery.md)

## Product walkthrough

| Prepare | Compare | Research | Review |
|---|---|---|---|
| Candidate HS code and contextual checklist | Extract invoice and packing-list fields; detect discrepancies | Search scoped sources and inspect citations | Review gaps, assessment snapshots and audit history |

**Demo scenario:** a synthetic shipment of 500 kg of green coffee contains a packing list showing 480 kg. The real workspace parses both documents and flags the 20 kg discrepancy. The operator reviews evidence and corrects fields without automatically certifying compliance.

Two experiences are available:

- **Public tour — `/demo`:** browser-only interactive walkthrough, no account or server required. Includes editable weight comparison, checklist, fixed evidence examples and reset. It does not execute AI or persist data.
- **Full-stack workspace — `/`:** authenticated projects, actual extraction, retrieval and review workflows. Choose **Coba demo workspace** to seed a personal synthetic project. Visit `/welcome` for the landing page.

[Actual Playwright screenshots](https://github.com/Faruuuqqq/xportready/actions/runs/48958809276#artifacts) — download the `synthetic-product-screenshots` artifact (30-day retention). [Static build artifact](https://github.com/Faruuuqqq/xportready/actions/runs/48958809282#artifacts) · [Demo script](docs/demo-script.md).

## Core capabilities

| Area | Implementation |
|---|---|
| Export preparation | HS candidates, contextual requirements, progress, JSON reports |
| Regulatory intelligence | 11 curated official-source summaries; jurisdiction and scope filters; lexical, semantic and hybrid retrieval; optional cross-encoder reranking |
| AI workflows | LangGraph assessments and bounded read-only research tools; optional Gemini, structural citation validation, evidence coverage checks and extractive fallback |
| Document intelligence | PDF/TXT extraction, optional Tesseract OCR, field-level provenance and invoice/packing-list consistency checks |
| Background processing | Celery + Redis, PostgreSQL job state, private S3-compatible originals, fenced retries and explicit result application |
| Collaboration | Organization-scoped RBAC, personal projects, audit events and protected document access |
| Regulatory monitoring | Opt-in approved-source snapshots, change detection, review history; no automatic legal interpretation |
| Product experience | Responsive Next.js workspace, collapsible navigation, document comparison, evidence panels, source filters and interactive public tour |

## System architecture

```mermaid
flowchart TD
  Visitor[Portfolio visitor] --> Static[Static landing and browser-only demo]
  Operator[Authenticated operator] --> UI[Next.js workspace]
  UI --> API[FastAPI / ASGI]
  API --> PG[(PostgreSQL + pgvector)]
  API --> RAG[Scoped retrieval and evidence policy]
  RAG --> PG
  RAG -. Optional .-> Gemini[Gemini]
  API --> Graph[LangGraph review and research]
  API --> Redis[Redis / Celery]
  Redis --> Worker[OCR and document worker]
  Worker --> PG
  API --> S3[Private S3-compatible originals]
  Worker --> S3
  Scheduler[Opt-in scheduler] --> Redis
  Redis --> Monitor[Regulation monitor]
  Monitor --> PG
  API --> Metrics[Prometheus / Grafana]
  API --> Traces[OpenTelemetry / Jaeger]
```

The backend is modular, with asynchronous document workers and a shared PostgreSQL source of truth. Authorization is enforced at the backend, not only in the UI. Static portfolio mode is isolated from live workflows.

## Engineering evidence

Measured in GitHub Actions with disposable synthetic workloads; not production traffic or service guarantees.

| Measurement | Result | Evidence |
|---|---|---|
| 100 VU, two workers, 30 s | 23,162 requests · 759 req/s · p95 210 ms · zero HTTP/business failures | [k6 run](https://github.com/Faruuuqqq/xportready/actions/runs/48957419191) |
| 20 VU short soak, 120 s | 33,269 requests · p95 14.56 ms · zero failures | [k6 run](https://github.com/Faruuuqqq/xportready/actions/runs/48955515855) |
| Retrieval comparison | Four retrieval methods, 39 development + 20 additional challenge cases, lexical Recall@3 100% on both sets | [Evaluation report](docs/evaluation.md) |
| Offline abstention | 14/17 development negatives; 3/8 challenge negatives | [Evaluation report](docs/evaluation.md) |
| Resilience | Logical PostgreSQL + local original restoration; real Celery process interruption and manual retry | [Recovery tests](docs/recovery.md) |
| Security | Backend RBAC, atomic Redis quotas, bounded request bodies; zero Critical matches in recorded image scans | [Supply chain report](docs/supply-chain.md) |
| Deployment | Local Kind rollout, Terraform validation, Compose observability, trusted local HTTPS smoke | [Staging CI](https://github.com/Faruuuqqq/xportready/actions/runs/48959004556) |

**Trade-offs and limitations:** the k6 test excludes live Gemini, OCR, auth and rate limiting. The latest repeat missed the 300 ms aggregate p95 threshold at 100 VU for both one and two workers (351 ms / 364 ms); earlier passes are not capacity guarantees. The small developer-labeled corpus favors TF-IDF over learned retrieval on ranking; recall is not factual accuracy. The challenge-set abstention result shows weak generalization to unsupported details. Critical scanner gates passed in a recorded run, but High matches remain under review. See [performance investigation](docs/performance.md) and [release gates](docs/release-checklist.md).

## Technology stack

| Layer | Stack |
|---|---|
| Frontend | Next.js, React, TypeScript, CSS, Playwright |
| Backend | Python, FastAPI, SQLAlchemy, Alembic, REST |
| AI / ML | TF-IDF, Sentence Transformers, pgvector, RRF, cross-encoder, LangGraph, optional Gemini |
| Data & jobs | PostgreSQL, Redis, Celery, SeaweedFS / S3 |
| Documents | PyPDF, Tesseract OCR, structured extraction |
| Infrastructure | Docker Compose, Caddy, Kubernetes / Kind, Terraform |
| Observability | Prometheus, Grafana, OpenTelemetry, Jaeger |
| Quality | Pytest, k6, GitHub Actions, dependency locks, Grype |

## Quick start

### Full-stack local demo

Prerequisite: Docker with Compose. Use synthetic accounts and files.

```bash
git clone https://github.com/Faruuuqqq/xportready.git
cd xportready
docker compose -f compose.yaml -f compose.postgres.yaml \
  -f compose.auth.yaml -f compose.frontend.yaml up --build
```

| Route | Purpose |
|---|---|
| http://localhost:3000/welcome | Product introduction |
| http://localhost:3000/demo | Public browser-only walkthrough |
| http://localhost:3000 | Real authenticated workspace |
| http://localhost:8000/docs | FastAPI OpenAPI documentation |

Register a synthetic account, click **Coba demo workspace**, inspect document discrepancies, explore the advisor and create an assessment. No external AI credential is needed for offline retrieval. Local HTTP cookies are not suitable for public deployment.

### Static portfolio preview

```bash
cd frontend
npm ci
NEXT_PUBLIC_PORTFOLIO_ONLY=true npm run build
python3 -m http.server 4173 --directory out
```

Open http://localhost:4173. This build contains the public tour and landing page, not the real backend workspace. [GitHub Pages publication guide](docs/portfolio-hosting.md) — verified static build, publication requires manual enablement.

### Optional full-stack profiles

Add the jobs overlay for private document processing; hybrid/rerank overlays for learned retrieval; observability/tracing overlays for metrics and traces; and opt-in watch scheduling for approved sources. See the [configuration guide](docs/configuration.md) for exact combinations. For an isolated VPS demo, use [portable HTTPS staging](docs/staging-vps.md). [Kind](infrastructure/kubernetes/README.md) and [AWS Terraform](infrastructure/terraform/aws-demo/README.md) are alternative infrastructure profiles, not hosted deployments.

## Documentation

[System design & ERD](docs/architecture.md) · [API walkthrough](docs/api.md) · [Architecture decisions](docs/adr/README.md) · [Interview guide](docs/interview.md) · [Product gallery](docs/gallery.md)

| Document | Contents |
|---|---|
| [Engineering case study](docs/case-study.md) | Design decisions, trade-offs, interview topics |
| [AI evaluation](docs/evaluation.md) | Retrieval comparison, abstention, challenge set |
| [Performance](docs/performance.md) | Load tests, optimizations, failed thresholds |
| [Recovery](docs/recovery.md) | Backup/restore and real worker interruption |
| [Supply chain](docs/supply-chain.md) | Dependency locks and image advisory review |
| [Configuration](docs/configuration.md) | Development setup and optional services |
| [Demo walkthrough](docs/demo-script.md) | Presentation flow and screenshots |
| [Release checklist](docs/release-checklist.md) · [Changelog](CHANGELOG.md) | Verification status and remaining risks |

## Project status

Full-stack prototype, browser-only tour, local observability, Kubernetes, static build and HTTPS staging are implemented and tested. No paid cloud resources have been provisioned. Remaining work includes public publication, live Gemini/managed tracing validation, independent legal and claim-level review, verified identity, malware scanning, remaining dependency/advisory review, and repeatable dedicated-runner performance testing.

**Author:** Achmad Faruq Mahdison · [GitHub](https://github.com/Faruuuqqq)

[Release candidate notes](docs/release-notes-rc1.md) · [Product gallery](docs/gallery.md). Gallery publication and pre-release creation use a one-time workflow that requires successful branded application CI and preserves only synthetic browser captures; actual GitHub release status is shown on the Releases page.
