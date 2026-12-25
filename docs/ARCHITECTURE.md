# V1 reference architecture (historical)

For current temporal graph v2 and enterprise target, see [Startup architecture](STARTUP_ARCHITECTURE.md).

# CommerceGraph AI | High-level system design

## Problem and novelty hypothesis
Commerce platforms commonly optimize conversion and relevance independently of policy evidence and downstream outcomes. CommerceGraph combines **evidence-linked retrieval, explicit unknown-state constraints, an auditable decision ledger, and policy-checked actions**. The implementation deliberately does not claim a world-first invention. See DATA_AND_RESEARCH.md for related systems.

## Implemented versus target

| Layer | Executable reference | Enterprise target |
|---|---|---|
| Ingest | Reproducible offline batch; schema checks, atomic artifact publish, SHA-256 | Signed event gateway, schema registry, CDC, outbox, Kafka partitions, DLQ |
| Search | In-memory word+character TF-IDF, top-K, bounded proxy adjustment | OpenSearch BM25, ANN/two-tower, RRF, WAND, LTR, learned query routing |
| Knowledge | RDF vocabulary/SHACL proposal; typed runtime evidence graph | RDF store or Neo4j, SHACL batch validation, temporal edges, per-tenant graph snapshots |
| Recommendations | Historical basket co-occurrence, temporal validation | Two-tower + ANN, session embeddings, diversity/fairness constraints |
| Decisions | Deterministic constraint evaluator; unknown fails closed | Calibrated multivariate scores, causal holdout experiments, uncertainty-aware action selection |
| Identity | Public shared read-only catalog + tenant-key scoped ledger | OIDC/JWT, RBAC/ABAC, per-tenant data isolation, consent, tenant-bound retrieval |
| Actions | Explain or block; never executes external side effects | Signed tool contracts, policy gateway, approval, outbox, compensation, webhook reconciliation |
| Storage | SQLite WAL, transactions, idempotency, decision digest | PostgreSQL partitioned ledger, row-level security, append-only audit external anchor |
| Web | Responsive same-origin HTML/CSS/JS | CDN frontend, API gateway, rate limiting, WAF, enterprise SSO |
| Observability | Health/readiness, latency header, persisted counts | OTel spans, logs, distributed metrics, SLO/error-budget alerts |

## Request path

```mermaid
flowchart LR
    UI[Storefront or Decision Studio] --> API[FastAPI + auth]
    API --> QU[Query understanding]
    QU --> RET[Hybrid retrieval]
    RET --> RANK[Relevance ranking]
    RANK --> CON[Closed-world constraint evaluator]
    KG[Evidence graph / policy version] --> CON
    CON -->|allowed| DEC[Decision response]
    CON -->|unknown or conflict| ABS[Abstain or clarify]
    DEC --> LEDGER[(Tenant decision ledger)]
    ABS --> LEDGER
    DEC --> ACT[Action gateway]
    ACT -->|no verified integration| BLOCK[Block / explain]
    ACT --> LEDGER
    EVT[Unverified event] --> LEDGER
```

## Offline path

```mermaid
flowchart TD
    UCI[UCI Online Retail II] --> V[Validate schema and lineage]
    V --> C[Historical catalog + cancel proxy]
    V --> T[Temporal invoice split]
    T --> R[Co-occurrence benchmark]
    C --> IDX[Hybrid retrieval index]
    R --> REC[Separate recommendation artifact]
    ESCI[Amazon ESCI] --> E[Official query group split]
    E --> M[Ridge relevance benchmark]
    CR[Criteo research-only] --> U[T-learner holdout]
    FP[Fashionpedia ontology] --> O[Optional mapping research]
    IDX --> API[Serving API]
    REC --> API
```

No customer IDs, source invoice IDs, or raw data are committed. No cross-dataset customer identity joins. UCI all-history aggregate is a descriptive retrieval artifact, not an evaluated production ranking model. The recommendation benchmark uses training-period baskets only.

## Data contracts / low-level components

- **Product**: SKU, title, reference price in GBP, positive transaction line count, cancellation line count, smoothed historical fraction, source and last observed timestamp. No stock or promise from historical rows.
- **SearchRequest**: query, optional typed budget/currency, stock requirement, delivery deadline with offset, acceptance of historical prices, ranking objective, bounded limit.
- **Decision**: UUID, tenant, normalized constraints, candidate relevance, constraint verdicts, evidence graph, model/policy version, creation time and SHA-256 payload digest. Digest detects corruption, not malicious database rewrite.
- **ActionRequest**: tenant-bound decision ID, selected product ID, action enum and idempotency key. Same key plus same payload returns prior result; mismatching payload returns HTTP 409. Only explanation allowed by the reference policy.
- **Event**: unique event ID, decision/product, outcome and time. Validate against displayed candidates and chronology. All events are unverified, not eligible for learning.
- **Evidence**: source, validity, fact class, assertion; production extension includes source identity, version, TTL, permissions, confidence, observed-at and valid-until.
- **REST**: /health, /ready, /api/v1/manifest, /search, /decisions, /decisions/{id}, /recommendations/{product_id}, /actions, /events, /metrics (API prefix where applicable).

## Request rules
Hard constraints are evaluated before user-visible ranking. No unverified live price, stock, ETA, refund or discount. Missing facts are not false positives. Support known single-product queries; abstain on complex negation, multi-item logic or unsupported scripts. Production query parser should use a typed DSL with conjunction/disjunction, guard against adversarial text and perform slot-level evaluation. Never allow retrieved content to define tool permissions. No LLM required for the reference system.

## Relevance and decisions
Word TF-IDF + character n-grams; stable tie-breaking. This is lexical/subword matching, **not neural dense semantic search**. Initial bounded cancellation proxy penalty is relevance-first, not causal optimization. Future ranking: lexical + dense top-K, constraint-eligible reranker, calibrated retained contribution model, action baseline and randomized holdouts. Objective: expected retained margin minus expected return and intervention costs. All predictions require uncertainty, population support and fairness review. Preserve good results even if low profit.

## Failure matrix

| Failure | Reference behavior | Production extension |
|---|---|---|
| Typo | Character n-grams; thresholded candidates | language-specific spell model + correction confidence |
| Unknown/zero results | abstain, no arbitrary fallback | explain, suggest user-approved relaxation |
| Query ambiguity | clarify | structured parser and slot confirmation |
| Price unavailable/stale or wrong currency | unknown, blocked | versioned live offer + FX validity |
| Stock/delivery unavailable | block commitment | signed inventory/ETA evidence TTL |
| Model missing | readiness 503 or recommendation 503 | cached previous validated model + circuit breaker |
| Duplicate action/event | transaction + key | durable inbox/outbox and dedup window |
| Idempotency mismatch | 409 | alert, reconciler |
| Unverified outcome | not training eligible | trusted webhook + attribution checks |
| Tenant mismatch | 404/401 | row-level security and isolation tests |
| Request malformed | Pydantic 422 | gateway schema/request-size/rate limits |
| Missing budget | no hard budget invented | unit normalization and evidence |
| Concurrent actions | SQLite BEGIN IMMEDIATE serializes key | Postgres unique constraint, optimistic inventory reservation |
| Database unavailable | request error, no side effect | 503, backoff, failover, circuit breaker |
| Partial ingest | atomic final artifact rename | staged validation + version promotion |
| Corrupted evidence | decision read rejects hash mismatch | tamper-evident distributed journal |
| Returns/cancellations confused | distinct semantics, no fit claim | merchant-confirmed return reasons and outcome maturity horizon |
| Prompt injection | no LLM/tool dispatch in reference | isolate untrusted text, allowlisted typed tools |
| Data poisoning | no online feedback training | quarantine, signed events, drift & quality checks |

## Sizing design (illustrative, not measurements)
Assume 10M products, 2M searches/day, 5x peak: average 23 QPS, illustrative peak 116 QPS. At a 200 ms p95 search budget, target roughly 24 in-flight peak requests (Little's law uses means; use measured service-time distribution to refine). 768-d float32 embeddings consume about 30.7 GB before ANN graph/metadata/replicas; quantization or sharding requires recall/latency experiments. Partition by tenant/catalog and capacity, not arbitrary shard count. Candidate retrieval p95 budget 80 ms, query parsing 20 ms, reranking/constraints 50 ms, serialization/network 50 ms. Validate with replay traffic, cold caches, index rebuild, slow dependencies and 2x stress. No current production latency claim.

## Deployment and recovery
Reference: one local container, read-only catalog mount, persistent local SQLite state, no live commerce connector. Production: HTTPS reverse proxy, stateless API replicas, tenant-scoped Postgres, rate limits, independently deployable offline pipelines, search index aliases, rollback model registry, blue/green deployment, health and readiness probes. RPO/RTO set with merchant requirements and verify restore drills. Clock sync and event-time handling necessary. API keys never exposed in source control. Production secrets via vault. No guarantee of regulatory compliance or high availability from this reference.
