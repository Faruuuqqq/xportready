# Detailed configuration and historical implementation notes

**Evidence-first export readiness intelligence for Indonesian coffee exporters targeting Japan.**

A local, single-user portfolio prototype combining contextual export checklists, source-grounded retrieval, and deterministic document comparison. It is not a legal advisory service, regulatory certification, or export clearance.

## Initial v0.3 foundation (historical)

- Four six-digit coffee HS-code candidates from roast and decaffeination attributes.
- Seven-item contextual checklist with authority, owner, source and user-recorded progress.
- SQLite default or PostgreSQL JSONB persistence with Alembic migrations and pgvector. Optional PostgreSQL account mode with isolated project ownership, Argon2 password hashing and revocable sessions.
- PDF and TXT extraction with editable fields, field-level page/method provenance, and opt-in Tesseract OCR for scanned PDF pages.
- Cross-document comparison of invoice and packing list, including shipment weight.
- Seven curated public-source summaries with authority, jurisdiction, topic, review date and URL.
- Offline TF-IDF retrieval, source citations and an abstention path. Optional multilingual sentence-transformer embeddings stored in pgvector with cosine search and reciprocal rank fusion.
- Optional Gemini generation using retrieved evidence, with extractive fallback.
- Typed Next.js 16/React workspace with responsive dashboard, checklist, document review, AI advisor, login and source library; legacy dashboard remains available. JSON report, OpenAPI and Docker setup.

## Next.js workspace (recommended)

Run the typed frontend with the existing FastAPI backend:

```bash
docker compose -f compose.yaml -f compose.postgres.yaml -f compose.auth.yaml -f compose.frontend.yaml up --build
```

Open **http://localhost:3000**. Register a synthetic demo account. To enable hybrid retrieval, add `-f compose.hybrid.yaml` before the auth/frontend overlays. The frontend overlay sets the allowed mutation Origin to localhost:3000 and preserves same-origin cookies through a Next.js API rewrite. With that overlay, use the Next.js workspace for authenticated mutations rather than the legacy dashboard at port 8000. For local development without Docker, start the Python backend at 127.0.0.1:8000, then run `npm ci` and `npm run dev` in `frontend/`. If auth is enabled, configure the backend Origin to http://localhost:3000 and local HTTP cookie settings. Node.js 22 recommended. The API target is configured by API_UPSTREAM at build time for the container.

The UI is a local prototype, not a hardened public deployment.

## Quick start (legacy dashboard)

Python 3.11+:

```bash
git clone https://github.com/Faruuuqqq/xportready.git
cd xportready
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Windows PowerShell: activate with `.venv\Scripts\Activate.ps1` instead.

- App: http://127.0.0.1:8000
- Swagger: http://127.0.0.1:8000/docs

Alternative: `docker compose up --build`. Compose binds to localhost and persists the SQLite state in a volume.

### PostgreSQL (opt-in)

```bash
docker compose -f compose.yaml -f compose.postgres.yaml up --build
```

The overlay starts PostgreSQL 16 with pgvector, waits for database health and applies Alembic migrations. The default Compose setup remains SQLite. The default database password is local-development-only; use a URL-safe secret if overriding it. The database port is not published by the overlay.

For an existing standalone PostgreSQL instance, install pgvector, set `DATABASE_URL=postgresql+psycopg://...`, run `alembic upgrade head`, then start FastAPI. To copy a previous SQLite file into the migrated database, run `python -m scripts.import_sqlite /path/to/exportready.db` from an environment with that same URL and dependencies. The importer is insert-only and does not delete or overwrite existing rows. Back up your data first. PostgreSQL currently stores project payloads in JSONB, not a fully normalized schema.

### Optional multilingual hybrid retrieval

The default stays lexical and does not download a model. The optional Docker profile installs model dependencies, migrates PostgreSQL, builds the index and caches model weights:

```bash
docker compose -f compose.yaml -f compose.postgres.yaml -f compose.hybrid.yaml up --build
```

The hybrid image is substantially larger. First startup requires downloading model weights; Docker builds and model downloads have not been verified here. For a non-Docker hybrid profile, install `requirements-embeddings.txt` in a Python environment with access to your migrated PostgreSQL instance, set `DATABASE_URL`, then run:

```bash
python -m scripts.index_regulations
XPORTREADY_RETRIEVAL=hybrid python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The embedding model is a 384-dimensional multilingual MiniLM sentence transformer. First use downloads model weights; the optional profile requires network/cache access and more memory than the MVP. For a host-run API, expose PostgreSQL only on loopback through an explicit local override or use a separately managed database. The PostgreSQL-only overlay does not publish the database port or install embedding dependencies; add the hybrid overlay to opt in. Reindex whenever curated sources change. Hybrid retrieval combines lexical and dense ranks with reciprocal rank fusion; the advisor reports `retrieval_mode`, including `lexical_fallback` if the vector index is unavailable or stale. The initial cosine cutoff (0.55) is a hypothesis, not a validated legal relevance threshold. CI tests pgvector SQL with deterministic synthetic vectors; the separate learned-model workflow also evaluates real downloaded models.

### Optional local authentication

```bash
docker compose -f compose.yaml -f compose.postgres.yaml -f compose.auth.yaml up --build
```

Open http://localhost:8000 (the configured origin), then register a synthetic demo account. The server uses opaque HttpOnly/SameSite=Strict session cookies, hashed session tokens, eight-hour expiry and per-account PostgreSQL project ownership. Mutating authenticated endpoints require the configured Origin. The overlay deliberately uses non-Secure cookies for localhost HTTP only; never expose it publicly. To combine with hybrid retrieval, add `-f compose.hybrid.yaml` before the auth overlay.

Existing anonymous projects remain anonymous and are **not** assigned to the first account; they are visible only in local mode. Back up your data before migrating. Organization roles and optional Redis throttling are implemented. Verified invitations, account recovery, email verification, MFA, TLS and public deployment hardening remain pending. Disabling registration only prevents new self-service accounts. For deployment, use a verified HTTPS origin, Secure cookies and external protections; this prototype is not production ready.

### Optional scanned PDF OCR

Add `-f compose.ocr.yaml` to your chosen Compose profiles (before or after the frontend overlay). It installs Tesseract English/Indonesian, Pillow and PDFium. OCR applies only to pages without a text layer. The limit is five OCR pages per upload, with a 12-second timeout per page, bounded raster size and the existing 5 MB/50-page file limits. The API reports page and extraction method for each recognized field, and manual edits are labeled separately. These are field candidates, not authentic document verification. Mixed pages with an incomplete embedded text layer may require manual correction. Synchronous upload remains available; the optional jobs profile runs OCR in a separate worker. Stronger file isolation remains planned.

### Asynchronous document processing (PostgreSQL, Redis, Celery, SeaweedFS)

Add `-f compose.jobs.yaml` after the PostgreSQL overlay. The profile starts a private S3-compatible bucket (SeaweedFS), Redis and an OCR-enabled Celery worker. All ports for Redis and SeaweedFS remain internal. Credentials are demo defaults only. Upload originals through the project-scoped job API, poll status, review extraction results and explicitly apply them to the project. A stale result is rejected if the target document was changed meanwhile. Failed jobs can be retried up to five attempts; queued/running jobs may be retried after five minutes. The worker retries transient storage reads twice. Job state is in PostgreSQL, not a Redis result backend. Original files are retained privately with SHA-256 verification; there is no automatic retention/deletion policy yet, so use synthetic files only. Redis persistence, outbox-based delivery, malware scanning and production bucket policies are pending. The default local S3 server is SeaweedFS because the pinned MinIO image could no longer be pulled in CI. The Boto3 adapter is provider-neutral and can still connect to a separately configured MinIO or other S3-compatible service. If you previously ran the MinIO profile, its volume is not reused; migrate originals to the new bucket before switching. The Next.js Documents page detects the async profile, enqueues uploads, polls job state, displays extraction candidates, offers retry and protected original downloads, and requires an explicit apply action. The previous synchronous upload endpoint remains available. CI includes a dedicated end-to-end worker test with a real Redis broker, Celery process, PostgreSQL job state, and a private SeaweedFS S3 bucket.

### Context-aware regulatory retrieval

The advisor accepts optional `jurisdiction`, `topic`, and ISO `as_of` filters. Scope and dates are checked before ranking; dense search retains the full-corpus hash while limiting candidate IDs. Explicit historical/date-specific queries exclude sources with unknown legal effective dates. All eleven current summaries have unknown effectivity: their review date is not a legal effective date. Such queries intentionally abstain until dated source versions are reviewed. This is a temporal filtering foundation, not verified historical legal coverage.

Add `-f compose.rerank.yaml` after the hybrid profile to enable a multilingual mMARCO MiniLM cross-encoder. It downloads additional model weights on first use; fallback is explicitly reported in response provenance. Cross-encoder scores are ranking scores, not probabilities of compliance. Tests cover filter logic, synthetic reranking and fallback; actual learned-model quality remains unverified.

### Reviewable compliance assessment (LangGraph)

The PostgreSQL profile supports a bounded LangGraph workflow: collect curated evidence linked to requirements, compute deterministic gaps, and assemble a structured draft. The report is persisted with project/corpus hashes, a trace, and a separate human review decision. Approving a stale draft is blocked. Reviewing a report acknowledges it; it does not mark the underlying requirements complete or grant clearance. The workflow does not run arbitrary tools, change documents, call external services or use an LLM to decide compliance. Gemini remains optional in the separate advisor. This is a controlled agent-workflow foundation rather than an autonomous LLM agent. The Next.js Assessments screen lists snapshots, generates drafts, shows findings and source links, records explicit review notes, rejects stale approvals, and exports JSON. The AI Advisor includes jurisdiction, topic and date filters with retrieval/reranking provenance. The API exposes list/create/review under `/api/projects/{pid}/assessments`.

### Controlled research agent (v0.6)

The Next.js Research agent page exposes the local mode and an explicit provider opt-in. POST `/api/projects/{pid}/research-agent` with a question and optional `use_provider: true`. LangGraph selects and executes at most three read-only tools: public regulatory search, project requirements, and document findings. Gemini function calling is opt-in and selects tools only; the server validates names and arguments and executes them within the authenticated project context. Tool results stay local, and the model receives only the user question and non-identifying product attributes. Do not include confidential information in the question. Without a key or on provider failure, the endpoint labels a local deterministic fallback. No model-chosen project IDs, arbitrary URLs, shell commands or writes are allowed. Tool results are returned as evidence, not an LLM compliance decision. Live provider calls have not been verified with credentials.

### Regulation Watch (manual and scheduled)

Run `python -m scripts.check_regulations` to list curated URLs. After reviewing site access terms and robots guidance, explicitly run `python -m scripts.check_regulations --fetch --source-id JP-HS-01` inside the migrated PostgreSQL API container. The checker only accesses exact curated HTTPS URLs on approved domains, rejects redirects and non-HTML/oversized pages, normalizes visible text, and records changed hashes with timestamps. It never adopts changes into the RAG corpus. The Next.js Regulation watch page displays the observed status, timestamps, source links and bounded plain-text change previews. A project-scoped read endpoint provides page-change status and bounded plain-text diff previews. Site redirects or access failures are reported by the CLI, not treated as unchanged. The initial snapshots are empty until a successful check; tests use synthetic pages only. Optional scheduled monitoring: add `-f compose.watch.yaml` after the PostgreSQL and jobs overlays. No fetching is enabled by default. Only after verifying site terms and robots guidance, set `XPORTREADY_WATCH_ENABLED=true` and a comma-separated `XPORTREADY_WATCH_SOURCE_IDS` (e.g. JP-HS-01). A dedicated Celery Beat/worker checks selected sources daily from 02:00 UTC (09:00 WIB), two minutes apart. Per-URL locking and a 20-hour scheduled cooldown suppress duplicates. Completed checks record outcomes including failures. The Next.js page shows an in-app unread-change count, last attempt outcome (including failures), and review notes. Review acknowledgments are scoped to the project and latest changed snapshot. The snapshot and check outcome are committed together. Use one scheduler instance. The UI exposes the latest 10 check attempts and 10 distinct snapshots per source, including project-specific review history. External notifications and legal verification remain pending. No live fetch was executed during development.

### Organization workspaces (v0.8)

Authenticated PostgreSQL accounts can create shared workspaces. Personal projects remain private. POST /api/projects?organization_id=ID creates a shared project. Owners manage admins, editors and viewers; admins manage editors/viewers only. Editors can mutate shared projects; viewers can read documents/reports and use read-only advisor/research. Access is enforced by membership-aware SQL. Key successful organization and project mutations write audit events in the same transaction. Revocation applies on subsequent access checks; already in-flight operations may complete. Audit entries are append-only through the application, not tamper-proof against database administrators. Latest 100 entries are available to owners/admins. The Next.js Organizations page supports organization creation, membership management, project workspace selection, read-only viewer controls and audit browsing. Direct addition by existing demo account email is not a verified email invitation. Use synthetic accounts; no owner transfer, organization deletion or personal project migration.

### Optional Gemini

Set `GEMINI_API_KEY` and `GEMINI_MODEL` in the environment, then restart the API. For Docker Compose, copy .env.example to .env and set the values. The backend never exposes the key to the browser. The model default in the example is gemini-2.5-flash; choose a model supported by your account.

Without a key, the advisor presents retrieved evidence rather than pretending to be a generative chatbot. Provider errors fall back to evidence-only mode. Live Gemini generation has not been tested with credentials. External calls may incur costs and send questions and public source excerpts to the provider; use synthetic data only. The citation check is syntactic, not a guarantee that claims are supported.

## Demo

1. Create Priangan Coffee — Japan: green coffee, not decaffeinated, dried, business use, 500 kg.
2. Confirm the six-digit HS candidate and review the source-linked checklist.
3. Upload samples/invoice.txt and samples/packing-list.txt.
4. Inspect the 500 kg versus 480 kg discrepancy. Correct extracted data only against the actual document.
5. Ask about phytosanitary certificates, PEB or food import notifications and inspect original sources.
6. Download the JSON readiness report. Progress is user-recorded documentation progress, not a clearance probability.

## Architecture

```mermaid
flowchart TD
  UI[Next.js workspace or legacy dashboard] --> API[FastAPI]
  API --> DB[(SQLite or PostgreSQL)]
  API --> Rules[Conditional checklist and HS rules]
  API --> Doc[PDF/TXT extraction]
  Doc --> Check[Deterministic comparison]
  API --> Ret[TF-IDF retrieval]
  Ret --> Corpus[Curated public source summaries]
  Ret --> Gemini[Optional Gemini generation]
  Ret --> Evidence[Evidence-only fallback]
```

## Tests and retrieval baseline

```bash
python -m pytest -q
node --check static/app.js
python -m evaluation.benchmark --mode lexical
```

To measure the learned profile against the same cases, run `python -m evaluation.benchmark --mode hybrid` inside a configured hybrid environment, for example `docker compose -f compose.yaml -f compose.postgres.yaml -f compose.hybrid.yaml exec web python -m evaluation.benchmark --mode hybrid`. The benchmark fails rather than mislabeling fallback as hybrid. It also reports mean retrieval latency (including model initialization if cold).

Historical v0.1 local verification: nine API tests passed and JavaScript syntax check passed. The offline retrieval smoke benchmark uses 13 hand-authored cases (10 answerable and 3 out-of-scope). In a local run against the seven-source corpus, mean Recall@3, MRR and abstention accuracy each reached 1.0. These are small in-corpus development checks, not independent evaluation, legal accuracy, LLM faithfulness or evidence of production performance. Expand the evaluation dataset before comparing learned embeddings or rerankers.

## Roadmap

| Milestone | Scope | Status |
|---|---|---|
| v0.1 | Local assessment, documents, retrieval, tests | Implemented |
| v0.2 | PostgreSQL, pgvector, migrations, optional account isolation | Implemented; organization RBAC pending |
| v0.3 | Next.js workspace, optional multilingual embeddings, hybrid search, corpus-hash freshness | Implemented; optional reranking and date filtering; verified legal versions and learned model evaluation pending |
| v0.4 | OCR, extraction evidence, Redis/Celery jobs, private S3-compatible storage | Implemented; real worker integration CI passed |
| v0.5 | Controlled LangGraph assessment, structured gap report and human review | Implemented |
| v0.6 | Controlled Gemini tool selection and read-only research UI | Implemented; live provider test pending |
| v0.7 | Opt-in scheduled monitoring, check audit and snapshot review | Implemented; live checks and deployment verification pending |
| v0.8 | Organizations, membership roles, project isolation and audit trail | Implemented; CI verification pending |
| v1.0 | Independent evaluation, security hardening, cloud deployment and observability | Planned |

## Frontend checks

From `frontend/`, run `npm ci`, `npm run typecheck`, `npm run build`, `npx playwright install chromium`, and `npm run test:e2e` (Python backend dependencies also required). The browser test starts a dedicated local FastAPI/SQLite instance and verifies project creation, checklist update, document upload, citation retrieval and report download. Do not run it against real customer data. A separate authenticated PostgreSQL browser scenario covers organization creation, adding a viewer, shared projects, read-only controls and membership revocation. Run it only against a disposable migrated database by setting E2E_AUTH_DATABASE_URL; the test leaves synthetic records. A committed npm lockfile is now available; use npm ci.

## Limitations

- Indonesia to Japan, green or roasted coffee only; the six-digit HS candidate is not binding national tariff classification.
- Sources are a small manually curated set, not a complete or continuously updated legal database. Verify the current rules with the relevant authorities. Critical requirements need human review.
- Authenticated PostgreSQL supports personal isolation and organization RBAC; email identity is not verified. Optional OCR handles blank-text scanned PDF pages; no file authenticity verification; opt-in page-change monitoring, not legal amendment verification. Do not expose the demo publicly or upload sensitive documents.
- Default retrieval is lexical. Optional hybrid retrieval requires the embedding extras, model weights, and a migrated/indexed PostgreSQL database. Learned-model performance is not independently evaluated. LangGraph runs a bounded deterministic assessment; Optional Gemini tool selection is bounded and read-only; there is no autonomous action execution.
- Synchronous uploads are parsed without retaining originals. The asynchronous profile retains private originals; no automatic retention policy. Parsing is size/page-limited but not fully sandboxed.
- Project mutations are serialized; stale asynchronous document results require a new upload. No production security or availability claim.

### Expanded retrieval quality evaluation (v0.9)

Run `python -m evaluation.quality --mode lexical --output /tmp/lexical.json`. The 31 author-labeled cases cover baseline, bilingual paraphrases, filters, temporal abstention, hard negatives and an adversarial prompt. Metrics include Recall@K, Precision@K (denominator K), MRR, nDCG, answerable coverage, negative abstention and latency. Failures are retained rather than tuned away. For learned modes, first migrate a dedicated PostgreSQL database and build the real embedding index with the existing index script; use `--mode semantic`, `hybrid`, or `hybrid-rerank`. Requested learned-mode failures abort instead of silently reporting lexical scores. The dataset is corpus-relative and not independent legal validation; an empty gold set can represent a question for which retrieved related text is insufficient. Retrieval abstention is not the same as answer faithfulness.

### Local API and RAG observability (v0.9)

Add `-f compose.observability.yaml` to the normal Compose stack after setting a local `GRAFANA_ADMIN_PASSWORD`. Prometheus is on localhost:9090 and Grafana on localhost:3001. The API metrics listener is disabled by default and is only exposed inside the Compose network (port 9100, no frontend rewrite). Metrics use bounded route templates and outcome labels, not questions, document contents, account IDs or project IDs. Dashboard panels show HTTP request rate, p95 latency, error rate, RAG retrieval mode, rerank outcome counters, advisor answer modes and structural citation validation. The listener is intended for one API process per container; multi-process metrics and worker metrics are not implemented. These are local observability templates, not a verified production deployment. The citation guard verifies source references and paragraph coverage only, not factual entailment or legal accuracy. Unsupported or structurally invalid provider output falls back to curated excerpts.

The `Learned RAG evaluation` Actions workflow uses a disposable pgvector database and CPU model weights to compare lexical, semantic, hybrid and hybrid-rerank modes. It runs once on addition and can be started manually later. It uploads the actual reports, refuses fallback and does not require Gemini credentials. Model download and execution remain subject to network availability. No result is claimed until the workflow completes.

### Corpus expansion and evidence coverage (v0.9)

Four Japan Customs guidance summaries cover import documents (FAQ 1107), declaration/NACCS (1106), import clearance (1101), and RCEP preference claims. Source URLs and checked dates are stored; no legal effective date is asserted. Rebuild the pgvector index after corpus changes. Existing benchmark reports remain tied to their corpus hash. The advisor has a conservative bilingual coverage policy for unsupported numeric tariffs, residue limits, organic certification and freight quotes. This is a rule-based guard, not calibrated semantic sufficiency. Gemini may explicitly abstain; offline fallback labels excerpts as related evidence, not verified answers. Retrieval quality metrics remain separate from answer policy; do not compare scores across different corpus hashes as a controlled experiment.

### Metadata-only OpenTelemetry tracing

Optional `compose.tracing.yaml` adds local Jaeger (localhost:16686) for inspection of advisor, retrieval, generation, agent and assessment spans. Traces contain static operation names, durations and allowlisted outcome categories; prompts, answers, documents, project/account IDs and exception contents are excluded. For a managed OTLP backend such as Langfuse, explicitly set `XPORTREADY_TRACING_ENABLED=true`, the HTTPS `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` provided by your deployment, and `OTEL_EXPORTER_OTLP_TRACES_HEADERS` with required authentication and ingestion-version headers in a secret environment. Do not commit credentials. See https://langfuse.com/integrations/native/opentelemetry and https://opentelemetry.io/docs/languages/python/exporters/. No external trace export is enabled by default. This is generic span export, not full Langfuse generation/token analytics. Local Jaeger and live Langfuse ingestion have not been verified; tests use in-memory spans.

See [evaluation protocol and recorded results](evaluation.md). V2 has 39 questions and separately evaluates offline advisor abstention; old retrieval cases remain intact. CI uploads both retrieval and advisor-mode JSON reports.

### Optional rate limiting (release candidate)

Add `-f compose.security.yaml` after the PostgreSQL/auth/jobs overlays. It disables registration (create demo accounts first) and enables Redis atomic fixed-window quotas: authentication 10/min per direct peer, AI 12/min per account, uploads 10/min per account and other protected API requests 120/min per account. A Redis failure returns 503 rather than bypassing protection. The API deliberately ignores forwarding headers; behind Next.js, unauthenticated users can share a proxy-peer quota. Configure trusted ingress-level client-IP limiting separately before exposing a public service. Fixed windows allow boundary bursts; quotas are request counts, not body-size or spending limits. Use HTTPS/secure cookies and disable registration for public deployments. No MFA, identity verification or password recovery is provided. Local-only overlay is not a public deployment recipe.

### Release engineering checks

The release-checks workflow runs a k6 baseline against a disposable PostgreSQL instance (10 VUs, 30 seconds, lexical/extractive, no Gemini, no auth/rate limiting), a lightweight Compose API/Prometheus/Grafana/Jaeger smoke test, and report-only Python/Node advisory scans. Thresholds: p95 <300 ms, HTTP and business failure rates <1%. Reports are uploaded as artifacts. Do not run the load script on a public or real data deployment. Scans are intentionally non-blocking while dependencies are assessed; a green workflow is not evidence of zero vulnerabilities.

### Local Kubernetes profile

See [infrastructure/kubernetes](../infrastructure/kubernetes/README.md) for a disposable kind cluster with PostgreSQL, Redis, a single API replica and Next.js frontend. Internal ClusterIP services only, no cloud resources or public ingress. The release workflow builds and loads both images and checks the rollout and unauthenticated access rejection. This profile omits OCR workers, object storage, scheduled monitoring and learned retrieval. Production orchestration and Terraform are separate follow-up work; do not use local HTTP cookies in a public environment.

### AWS demo infrastructure (Terraform)

See [Terraform AWS demo](../infrastructure/terraform/aws-demo/README.md). The module defaults to zero resources and describes an explicitly opted-in single-instance demo accessed through SSM, with no inbound ports. CI performs init, format and validation only. No AWS credentials, real plan or apply are used. Costs require explicit operator review. See [release checklist and measured baseline](release-checklist.md).

### Request body protection

API mutation bodies are bounded before framework parsing: 64 KiB normally, 6 MiB including multipart overhead for invoice/packing uploads (existing 5 MiB file limit remains). The guard checks both declared length and accumulated ASGI chunks and times out after 30 seconds. Authenticated project access and rate limiting run before parsing. Failed authentication attempts on protected paths have an additional per-direct-peer quota when Redis limits are enabled. The latter is checked after session lookup, not a database DoS prevention mechanism. Public ingress must still enforce connection concurrency, timeout, and request size limits; bounded buffering does not cap aggregate process memory.

See [recovery drills](recovery.md) for PostgreSQL logical backup/restore, local originals and stale document-attempt fencing. CI uses synthetic data only. Production object-store recovery and crash timing remain separate verification work.

Release checks now run separate 10/50/100-VU PostgreSQL lexical workloads (30 s each) and a 20-VU authenticated owner/viewer/outsider workload with expected 404 denials. All use disposable synthetic data; rate limiting is disabled for throughput measurement. Each workload publishes its own result and threshold failures remain visible. These are not capacity ceilings or long-running soak tests.

The source library supports client-side search and jurisdiction filtering over the curated source catalog. Release UI polish includes a keyboard skip link, accessible progress label, narrow-screen layout and clearer abstention messaging. Browser tests exercise the source filter and 360px viewport; this is not a complete accessibility audit.

See [performance investigation](performance.md) for measured 10/50/100 VU and authenticated results, including failed latency thresholds and the next optimization hypothesis. No threshold is relaxed.
