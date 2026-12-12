# Architecture and data model

Based on the implemented FastAPI modules, Compose profiles and Alembic revisions 0001–0008. The static portfolio tour is isolated from the authenticated backend.

## Deployment topology

```mermaid
flowchart LR
  Visitor --> Pages[Static portfolio]
  Operator --> Edge[Caddy HTTPS staging]
  Edge --> UI[Next.js]
  Edge --> API[FastAPI]
  UI --> API
  API --> PG[(PostgreSQL / pgvector)]
  API --> Redis[(Redis quotas and broker)]
  Redis --> Worker[Optional Celery document worker]
  Worker --> PG
  API --> Objects[(Private S3-compatible originals)]
  Worker --> Objects
  API -. optional .-> Gemini
  API --> Metrics[Prometheus / Grafana]
  API --> Trace[OpenTelemetry / Jaeger]
```

The minimal HTTPS profile does not enable the worker, object store, learned retrieval or observability by default. Compose overlays add those capabilities. Kind is a local cluster profile, not a managed cloud deployment.

## Physical ERD (key columns)

```mermaid
erDiagram
  ACCOUNTS ||--o{ ACCOUNT_SESSIONS : has
  ACCOUNTS |o--o{ PROJECTS : creates
  ACCOUNTS ||--o{ ORGANIZATION_MEMBERS : joins
  ORGANIZATIONS ||--o{ ORGANIZATION_MEMBERS : contains
  ORGANIZATIONS |o--o{ PROJECTS : scopes
  ORGANIZATIONS ||--o{ ORGANIZATION_AUDIT : records
  PROJECTS ||--o{ DOCUMENT_JOBS : processes
  PROJECTS ||--o{ ASSESSMENT_RUNS : snapshots
  ACCOUNTS |o--o{ ASSESSMENT_RUNS : reviews
  PROJECTS ||--o{ REGULATION_REVIEWS : acknowledges
  REGULATION_OBSERVATIONS ||--o{ REGULATION_REVIEWS : referenced
  ACCOUNTS |o--o{ REGULATION_REVIEWS : reviews
  REGULATION_OBSERVATIONS |o--o{ REGULATION_OBSERVATIONS : previous
  ACCOUNTS {
    text id PK
    text email UK
    text password_hash
  }
  ACCOUNT_SESSIONS {
    text token_hash PK
    text user_id FK
    timestamptz expires_at
  }
  ORGANIZATIONS {
    text id PK
    text name
  }
  ORGANIZATION_MEMBERS {
    text organization_id PK,FK
    text user_id PK,FK
    text role
  }
  PROJECTS {
    text id PK
    text owner_id FK
    text organization_id FK
    jsonb payload
  }
  DOCUMENT_JOBS {
    text id PK
    text project_id FK
    text object_key UK
    text sha256
    text state
    int attempt
    text run_token
    jsonb result
  }
  ASSESSMENT_RUNS {
    text id PK
    text project_id FK
    text reviewed_by FK
    text project_hash
    text corpus_hash
    text state
    jsonb result
  }
  ORGANIZATION_AUDIT {
    bigint id PK
    text organization_id FK
    text actor_id
    text action
    text target_id
    jsonb details
  }
  REGULATION_OBSERVATIONS {
    bigint id PK
    bigint previous_id FK
    text source_url
    text content_hash
    text normalized_text
  }
  REGULATION_REVIEWS {
    text project_id PK,FK
    bigint observation_id PK,FK
    text reviewer_id FK
    text note
  }
  REGULATION_CHECKS {
    bigint id PK
    text source_url
    text outcome
    text trigger
  }
  REGULATION_VECTORS {
    text source_id PK
    text corpus_hash
    text model_id
    vector embedding
  }
```

The last two tables are independent: checks correlate by source URL; vector source IDs refer to the curated JSON catalog, not a foreign-key table. Audit actor_id is text without a database FK. Project payload stores checklist and extracted fields in JSONB. The partial unique owner index, project creator constraint, job state constraints and composite membership keys complement application-scoped authorization. See [migrations](../migrations/versions).

## Document job sequence

```mermaid
sequenceDiagram
  actor User
  participant API
  participant DB as PostgreSQL
  participant S3 as Object store
  participant Q as Redis / Celery
  participant W as Worker
  User->>API: POST document job
  API->>DB: Check write access
  API->>S3: Store original
  API->>DB: Persist queued job
  API->>Q: Submit job ID and attempt
  API-->>User: 202 Accepted
  Q->>W: Deliver
  W->>DB: Claim queued attempt / run token
  W->>S3: Read and verify SHA-256
  W->>W: Extract fields
  W->>DB: Fenced completion
  User->>API: Poll and review
  User->>API: Apply reviewed result
  API->>DB: Check access and unchanged base document, update transactionally
```

A failed enqueue or interrupted worker may require manual retry. No transactional outbox or automatic exactly-once guarantee.

## Advisor sequence

```mermaid
sequenceDiagram
  actor User
  participant API
  participant DB
  participant R as Retrieval
  participant G as Optional Gemini
  User->>API: Scoped question
  API->>DB: Authorize and load project
  API->>R: Eligible sources and rank
  R-->>API: Evidence and retrieval metadata
  alt Unsupported coverage or no evidence
    API-->>User: Abstain
  else Eligible evidence
    opt Provider configured
      API->>G: Question and evidence
      G-->>API: Candidate answer
      API->>API: Validate citations or abstention
    end
    API-->>User: Validated structure or extractive evidence
  end
```

Citation structure is not claim-level entailment. See [evaluation](evaluation.md).

## Authentication sequence

```mermaid
sequenceDiagram
  actor Browser
  participant API
  participant DB
  participant Redis
  Browser->>API: POST login (Origin checked)
  API->>Redis: Optional direct-peer quota
  API->>DB: Verify password hash
  API->>DB: Persist hashed opaque session token
  API-->>Browser: HttpOnly SameSite cookie
  Browser->>API: Protected request
  API->>DB: Lookup session
  API->>Redis: Optional quota
  API->>DB: Query with current membership / owner scope
  API-->>Browser: Scoped response or denial
```

Secure cookies require HTTPS staging. Local HTTP cookies are only for isolated development. Account verification, MFA and recovery remain absent.
