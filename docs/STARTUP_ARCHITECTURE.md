# CommerceGraph AI 2.0 | Startup technical blueprint
**Technical reference and staged commercial architecture | December 2026**

## 1. Product and commercial thesis
CommerceGraph is a commerce decision control plane for retailers, marketplaces and commerce agents. It does not replace PIM, ERP, OMS, WMS, search engines, or the merchant's authority. Tenant catalog changes become evidence; the platform discovers candidates, evaluates user requirements, returns replayable decision certificates, and (after merchant integrations) enforces authorization before proposed side effects. Begin with one category where wrong decisions are costly: compatibility-constrained electronics/accessories or size/fit-sensitive fashion. First customer pilot is read-only/shadow ranking, not autonomous checkout. Charge per merchant base subscription and decision volume; offer evidence/quality analytics. Demonstrate reduced unsupported claims and fewer bad recommendations without sacrificing qualified conversion. Real pricing and ROI need customer discovery. Do not claim a world-first or zero scope for improvement.

**Product hypothesis:** A time-aware, provenance-classified constraint graph and independent proof verifier, linked to observed commerce outcomes, can improve decision quality and auditability relative to relevance-only retrieval. Proofs attest to policy evaluation given evidence; they do not prove source truth, user satisfaction, or revenue.

## 2. Research-to-design decisions
| Reference | Design use | Not claimed |
|---|---|---|
| [Amazon COSMO, SIGMOD 2024](https://www.amazon.science/publications/cosmo-a-large-scale-e-commerce-common-sense-knowledge-generation-and-serving-system-at-amazon) | Intent/use-case relation proposals from behavioral and textual evidence; candidate knowledge, human/ML quality gate | COSMO reproduction or verified product facts from LLMs |
| [Amazon ESCI](https://www.amazon.science/code-and-datasets/shopping-queries-dataset-a-large-scale-esci-benchmark-for-improving-product-search) | Exact/substitute/complement/irrelevant evaluation axes | ESCI product IDs joined to UCI |
| [W3C PROV-O](https://www.w3.org/TR/prov-o/) | Fact lineage, source entity/activity/agent | Runtime PROV entailment |
| [W3C SHACL](https://www.w3.org/TR/shacl/) | Ontology shape validation in target admission plane | Current reference executes full SHACL |
| [Snodgrass, Developing Time-Oriented Database Applications in SQL](https://www2.cs.arizona.edu/~rts/tdbbook.pdf) | Valid and transaction time semantics | Exact historical knowledge before import |
| [Proof-carrying authorization](https://static.usenix.org/publications/library/proceedings/sec02/full_papers/bauer/bauer_html/pcaproto.html) | Separate producer/verifier, bounded permission and freshness | Cryptographic proof of external truth |
| [Joachims et al., Unbiased Learning-to-Rank with Biased Feedback](https://arxiv.org/abs/1608.04468) | Exposure propensity and bias-aware training where assumptions hold | Causal effect from UCI cancellation proxy |

## 3. Logical architecture (target)
```mermaid
flowchart LR
 subgraph Ingest
 PIM[PIM ERP OMS WMS feeds] --> GW[Signed CDC webhook batch gateway]
 WEB[Consented impression and outcome events] --> GW
 GW --> K[Kafka schema registry inbox DLQ]
 K --> CLEAN[Normalize units entity resolution dedup]
 CLEAN --> ADMIT[Ontology and evidence admission]
 ADMIT --> RAW[(Immutable encrypted object lake)]
 ADMIT --> KG[(Bitemporal fact ledger PostgreSQL)]
 KG --> OUT[Transactional outbox]
 OUT --> PROJ[Graph and search projections]
 end
 subgraph Decision
 Q[Storefront agent API] --> EDGE[OIDC Gateway auth rate limits]
 EDGE --> QU[Typed intent compiler]
 QU --> RET[Lexical dense graph candidate union]
 PROJ --> RET
 RET --> RANK[Calibrated relevance and outcome rerank]
 KG --> SOLVE[Temporal constraint solver]
 RANK --> SOLVE
 SOLVE --> CERT[Decision certificate signer]
 CERT --> V[Independent policy verifier]
 V --> DEC[(Decision audit ledger)]
 V --> RESP[Ranked decisions or clarify abstain]
 V --> ACT[Merchant action gateway]
 ACT --> OMS[Authorized merchant API]
 end
 subgraph Learn
 OMS --> GW
 DEC --> EVAL[Point-in-time feature and exposure joins]
 RAW --> EVAL
 EVAL --> EXP[Offline evaluation and randomized experiments]
 EXP --> REG[Model and rule registry]
 REG --> QU
 REG --> RANK
 end
```
Control plane: tenant registration and source authorization, ontology/policy/model versions, feature flags, key management, approvals, retention/deletion, billing, audit, SLOs. Data plane: bounded retrieval and constraint enforcement. Future agents use typed proposal tools; they cannot modify permissions or fabricate facts. Start with modular monolith + PostgreSQL and OpenSearch. Separate services only for independently scaling boundaries. Kafka, Neo4j, Redis, GPU pools, Kubernetes are adoption-stage choices, not mandatory on day one.

## 4. Ontology and data contracts
**Entities:** Tenant, Catalog, ProductConcept, SKU, SellerOffer, Brand, Category, Variant, AttributeValue, CompatibilityTarget, UserIntent, Location, InventoryPosition, ShippingQuote, Policy, EvidenceSource, Assertion, Decision, ActionProposal, Exposure, Order, Outcome.
**Relations:** IS_VARIANT_OF, IN_CATEGORY, HAS_ATTRIBUTE, COMPATIBLE_WITH, USED_FOR, CO_PURCHASED_WITH, OFFERED_BY, AVAILABLE_AT, SHIPS_TO, SUBJECT_TO_POLICY, DERIVED_FROM, SUPERSEDES, GENERATED_DECISION, DISPLAYED_AS, RESULTED_IN.
**Authoritative facts:** authenticated manufacturer/catalog specs; scoped offer/inventory; merchant policy. **Observed facts:** transaction/event happened, never assumed ongoing. **Inferred facts:** text extraction, embeddings, behavioral associations with model/corpus provenance, confidence and validation. **Proposals:** untrusted and do not satisfy hard requirements until verified by trusted source. No open-world negation as proof of absence. A source priority rule cannot silently resolve equally authoritative contradictory facts.

Fact schema: tenant_id, fact_id, subject_id, predicate, object_id/value (typed JSON), evidence_class, source_id/version, source record hash, valid_from/valid_to, recorded_from/recorded_to or immutable correction link, observed_at, received_at, TTL, entity granular scope, unit/currency, confidence where calibrated, status. Half-open intervals [from,to). Version identity is partitioned by tenant/catalog. Corrections preserve previous knowledge. Replay filters valid_from <= valid_at < valid_to and recorded_from <= known_at < recorded_to. Backdated events do not rewrite past knowledge. Revocations and corrections must invalidate affected proofs even when the old business validity remains.
**Event envelope:** tenant, source, event_id, source sequence, schema version, event time, receive time, payload hash, authorization signature, correlation and causation IDs, optional tombstone. Verify signature and authorization, enforce idempotency per source, quarantine pending identity conflicts/units/clock skew, use inbox/outbox and deterministic replay. Consumers are at-least-once; delivery semantics do not guarantee exactly-once external effects.

Example mapping (hypothetical, not training data): merchant supplies offer O1 for SKU A, price ₹1,999, valid 09:00–11:00, observed 09:00, recorded 09:03. At 09:02 valid-time query with knowledge cutoff 09:02 may not know the price. At 09:04 it does. At 11:00 the quote expires. If correction received 09:10 states ₹2,499 from 09:00, then replay knowledge 09:05 yields ₹1,999, replay knowledge 09:11 yields ₹2,499. Current proof generated before correction requires revalidation.

### Actual graph materialization (reference)
1. UCI cleans raw transaction lines, removes malformed codes/negative purchases from positive observations. Product identifiers remain source-local IDs.
2. All-history SKU aggregate becomes HISTORICAL_TITLE, TITLE_TOKEN and HISTORICAL_REFERENCE_PRICE property-graph edges. Conservatively activate the descriptive catalog after the final observed calendar day; do not use it as a point-in-time pre-cutoff catalog.
3. Training-period basket item relationships become CO_PURCHASED_WITH directed top-neighbor edges with shared count and score. Association does not imply compatibility.
4. Monthly positive transaction observations become OBSERVED_MONTH_PRICE edges, with month, median, min, max and count. Month window is an aggregation period, not a continuously valid quote. Source dates are timezone-naive; calendar windows use UTC boundaries as a convention, not as evidence of source offsets. No historical customer ID is distributed.
5. Artifact hash + graph schema version identifies an immutable scope. SQLite graph store materializes facts in one transaction, indexed by subject/predicate and predicate/object. Each assertion has immutable ID, valid interval, ingestion knowledge timestamp and source. Test-only append/supersedes models late arrivals and corrections. Public API has no write endpoint.
6. Server graph scope is shared, licensed public data; tenant-specific catalogs, source trust registry and graph mutation permissions are future commercial requirements.

## 5. Offline ML and knowledge lifecycle (target)
- Source lake: object versioning, partition event date and tenant, schema/version manifests, deletion index and dataset licenses. Raw data access least-privilege.
- Entity resolution: exact GTIN/manufacturer part/tenant SKU first, alias maps and constrained probabilistic matching second; ambiguous matches review queue. Never merge similar variants solely by embedding.
- Candidate knowledge extraction: catalog attributes plus candidate triple generator (rules/LLM) -> schema checks -> contradictions and source verification -> calibrated classifier/human review -> graph admission. Inference provenance cannot be promoted into authoritative factual class without source evidence.
- Query compiler: locale/language detection, Unicode normalization, transliteration, spell candidates, entity linker, structured numeric units/currencies, conjunction/disjunction/negation and slot confidence. LLM fallback only emits JSON DSL under schema; deterministic compilation, ask clarifying question when confidence inadequate. Do not execute generated SQL or Cypher.
- Lexical training: synonym/category dictionaries and BM25; dense: multilingual bi-encoder contrastive loss using E/S positives with calibrated weights, in-batch/hard negatives, relation-aware complements trained separately. 384/768-d ANN HNSW benchmark. Cross-encoder or LambdaMART reranking calibrated per locale/category; use text vector, graph path, attribute matches, query/product popularity and exposure-controlled signals. Feature contracts include units and missing indicators. Evaluate temporal test sets and no product/customer leakage.
- Graph inference: typed traversals (bounded depth 2–3, edge fanout and cost cap), path provenance, safe materialized rules; train GNN only if ablation justifies cost. Do not use learned graph embeddings as factual proof. Explicit policy semantics handle open-world missingness.
- Recommendations: candidate sources include co-purchase (baseline), session sequential model, two-tower, complementary relation, substitutes; obey inventory, compatibility, diversity, price, user consent; personalized features only with lawful consent and deletion handling.
- Outcome: verified order/cancellation/return fulfillment events joined through exposure IDs. Define observation horizons and right censoring. Train separate calibrated event probabilities and cost/margin estimates only with merchant data. Negative net-return signals are not causal without identification and experiment.

## 6. Inference pipeline (target)
1. Authenticate merchant and resolve catalog permissions. Normalize request and record idempotent correlation ID; bound user input and tool calls.
2. Parse intent into typed ConstraintProgram: target category, explicit conditions (AND/OR/NOT), numeric units, locale, fulfillment location/deadline, soft preferences, unknown slots. Distinguish discover vs compare vs quote vs commit. No silent relaxation; clarification is a first-class response.
3. Fetch versioned graph/index snapshots with completeness watermark. Run BM25, ANN, bounded graph traversal in parallel, e.g. each top 200. Union/dedup by scoped SKU, RRF or calibrated fusion. Over-fetch eligible candidates. Graph paths include intent-to-category-to-SKU, capability-to-compatible-to-SKU, or eligible offer-to-SKU. Behavioral edges support discovery only.
4. Fetch bulk feature/evidence bundles, point-in-time graph state. Reject invalid entities, conflicts and unavailable authoritative evidence. Three-valued logic: AND fails on any fail, unknown otherwise; OR passes on any pass, unknown otherwise; NOT unknown remains unknown. Unknown excludes hard commitment, but can be displayed as explicitly unverified discovery.
5. Rank only admissible candidates by calibrated relevance (primary floor) and expected retained contribution. Illustrative objective E[margin net of return, cancellation, incentive, fulfillment cost | x,a] - E[same | x,no action], constrained by relevance and safety. With no identified causal effect use relevance-only or descriptive objective and abstain from revenue claims. Diversify and enforce merchant/user constraints.
6. Form decision envelope with tenant, decision ID, policy version, model/index/graph versions and watermark, typed requirements, selected SKU/offer, scope/purpose, fact IDs/digests, rule outputs, issued time/expiry, signer key ID. Sign via KMS asymmetric key; verification service reads trusted evidence independently and recomputes policy, verifies key/expiry/revocation and exact permissions. Signature is a guarantee about integrity, not correctness of merchant inputs.
7. Return only evidence-supported claims as such; clarify/abstain if no eligible results; UI shows trace, missing facts, and ways to explicitly relax restrictions. Agent may propose an action, never grant itself permission.
8. Merchant action (future): revalidate proof, tenant and role, source freshness, current offer/inventory/policy, anti-fraud and consent at the merchant system; require approval for sensitive operations. Atomic compare-and-set or merchant reservation with quote token and idempotency key. Use outbox and reconciliation for uncertain commit; never retry a payment blindly. Signed certificate alone is not a reservation.
9. Record exposure and propensity, verified events, exact versions and observed outcomes; append evidence; delayed supervised retraining and rollout with guardrails, never untrusted online self-training.

### Executable reference slice
FastAPI v2 -> word/character TF-IDF retrieval + real reverse TITLE_TOKEN graph traversal + CO_PURCHASED_WITH adjacency -> deterministic score -> typed hard checks against persisted graph -> signed HMAC evidence certificates -> tenant-scoped decision ledger -> independent recomputation using fact store -> timeline and proof workbench. Public API does not implement merchant actions, dense retrieval, learned causal ranking, full constraint-language logic, online graph updates or live source trust. The HMAC verifier shares the secret with producer in the local process, so it is independent of ranking but not independently deployed or publicly verifiable. Production needs asymmetric signing and separately authorized verifier. Credentials required for production auth mode do not make the reference production-ready.

## 7. State and failure semantics
| Case | Decision |
|---|---|
| Missing query/ambiguous typed requirement | 422 or clarify; no guessed facts |
| Material/color/size/compatibility absent | unknown; never infer verified attribute from title/behavior |
| Contradictory authoritative price | unknown; escalation, no promise |
| Wrong currency/unit | unknown unless verified dated conversion |
| Expired quote / stale inventory | block promise; refresh via authorized connector |
| Late data, out-of-order sequence | quarantine or append correction; knowledge-time replay remains stable |
| Cache/index projection lag | compare watermark, source-of-truth validation; use stale cache only for clearly labeled discovery |
| Empty results | no-result + explicit relaxation proposal |
| Graph unavailable | disable proof-dependent decisions; optional unverified discovery only |
| LLM down or injected instructions | typed deterministic fallback/clarification; no tool privileges from retrieved text |
| Duplicate events and retries | idempotent inbox/outbox, immutable audit; conflicting key returns 409 |
| Tenant mismatch / object ACL | reject before retrieval; per tenant row/index restrictions, policy verifier binds scope |
| User deletion / consent revocation | stop use, delete/pseudonymize subject-specific data; audit minimal necessary material per policy |
| Proof replay/expiry/tampering | reject; use fresh evidence and idempotency |
| Merchant action uncertain | reconciliation state; no blind retry |
| Data drift or learned model failure | previous approved model, shadow rollback, baseline and guardrails |
| High-fanout graph or traffic spike | bounded traversal, queue/backpressure, deadlines and circuit breakers |
| Poisoning or unverifiable outcome | quarantine; not used to train |
| Sensitive data in logs | redact, retain minimal, tenant-scoped audit |
| Payment fraud or refund policy | merchant-owned tool and approval; proof discovery cannot authorize |

## 8. Infrastructure, performance and economics (targets, not measured)
**Pilot:** managed Postgres temporal fact/decision store (RLS and partitioning), OpenSearch lexical/ANN, stateless API on managed containers, object storage, secret manager/KMS, OTel, central logs, CDC; optional Redis for version-keyed caches. Neo4j or dedicated graph projection only if bounded SQL adjacency does not meet workload. Use asynchronous workers for LLM knowledge extraction and training, never LLM per ordinary search unless value and SLA validated.
**Scale example:** 10M SKU, 5M queries/day = 57.9 average QPS; 8× burst = 463 QPS. At measured mean 120ms (assumed), ~56 in-flight by Little's law. If a load test shows 35 QPS/replica at SLO, ceil(463/35)=14, plus failover headroom (e.g. 18). Measure CPU, heap, index segment merge, ANN recall, cache miss, graph fanout and DB read/write IOPS. 10M x 384 x 4 bytes = 15.36 GB raw vectors, excluding ANN, metadata, replicas; 50 4-byte-token graph edges per product means 500M edges, so measure storage and use projections/partitioning, not a single huge graph assumption. Proposed p95 API SLO 250ms for no-LLM discovery: auth 15, parsing 20, parallel retrieval 80, eligibility+rerank 65, proof+audit 40, network/serialization 30; p99 650ms initial target, 99.9% availability. Validate empirically (cold/warm, concurrent tenant load, graph fanout, failover). Agent-assisted clarification separate latency tier.
**Cost model:** per 1k decisions = (API CPU+memory runtime + retrieval DB/ANN IOPS + cache + signing/log storage + allocated shared infra + model inference)/processed decisions × 1000. LLM parser path adds miss fraction × (input tokens × rate + output tokens × rate). Instrument actual costs, don't buy fixed GPU infra until utilization justifies. Startup KPI: gross margin per tenant and qualified decisions per dollar.

## 9. Security and governance
OIDC/API gateway tenant-scoped identity; RBAC + ABAC roles (source admin, reviewer, developer, analyst, action operator); Postgres RLS, search-index ACLs, graph projection tenant filters, per-tenant encrypted keys, scoped secrets, KMS key rotation, signed connector events, outbound allowlists, WAF/rate limits, request size limits, immutable audit with external hash anchoring. Separation of proposer and authorized executor. Encrypt transport and storage, least privilege, artifact signing/SBOM/dependency scanning, test cross-tenant invalid object references, SAST/DAST and external review. Privacy by minimization and consent; retention and deletion, no customer PII in public demo. No regulatory compliance claim without review. RPO/RTO targets 5min/60min pilot subject to contract and restore drills; multi-zone backups, staged index aliases, tested failover, key recovery/rotation, on-call runbooks.

## 10. Acceptance matrix and experiments
- Relevance: NDCG@10, MRR, Recall@100, ESCI class F1 and query-level confidence intervals per category/locale, graph-only vs lexical/dense+graph hybrid ablation.
- Constraint safety: exact match truth-set precision/recall, unsupported assertion rate, hard-violation rate, useful coverage, unknown correctness, conflicting evidence and timeframe replay. Require zero critical violations on curated golden cases, not claim zero real-world risk.
- Proof: valid proof acceptance, tamper/expired/wrong tenant/policy/evidence change rejection, false rejection and verifier latency. Failure injection, concurrency and merchant TOCTOU tests before live action.
- Recommendation: temporal Recall@K/NDCG, novelty/diversity, compatibility failure, cancellation/return outcomes only once verified.
- Outcomes: randomized control/baseline and experiment arm with recorded exposure propensity; report incremental retained contribution per eligible session, conversion, return rate after maturity plus user relevance, fairness, refunds, availability, latency guardrails. Calculate sample size from actual variability, preregister stopping rule, confidence/uncertainty; avoid observational causal assertions. IPS/DR only if overlap and propensity assumptions validated. Never use cancellation proxy as causal return labels.
- Engineering: query p50/p95/p99, QPS, SLO/errors, stale-index age, timeliness, cost/1k, lag/DLQ, data coverage and completeness, evidence-conflict rate, proof issue/verification, concurrency and disaster recovery.
- Deploy: unit and integration CI, repeatable data/hash, offline candidate prior baseline, shadow traffic, canary rollback, independent security validation, tenant incident drill, customer acceptance. Promotion only on explicit acceptance.

## 11. Startup execution milestones
| Phase | Exit criteria |
|---|---|
| Reference/demo | Public data ingestion, materialized graph, query paths, temporal timeline, signed proof, replay and regression tests. |
| Design partners | Interviews with 5–10 qualified retailers, 1 committed design partner; understand catalog quality, search pain, economic loss, compliance and data permissions. |
| Pilot | One vertical, read-only PIM/OMS connector, verified attributes and prices, human-reviewed ground truth, shadow traffic and offline baseline; separate environments and security review. |
| Paid launch | Tenant-isolated data plane, SSO, data deletion/retention, measured SLA, monitoring and backup restore, onboarding and billing; A/B test with partner. |
| Controlled actions | Approval scopes, merchant transactional reservation, independent proof verification and reconciliation. |
| Expansion | Only after clear value: multilingual, dense reranker, additional vertical ontologies, causal policy optimization and managed integration marketplace. |

## 12. Repository navigation
- Runtime graph: commercegraph/temporal_graph.py; proof: commercegraph/proof.py; graph retrieval and DSL: commercegraph/v2.py; API: commercegraph/api.py.
- Data: pipelines/retail.py, pipelines/temporal.py, pipelines/recommend.py; artifacts in data/demo (CC BY 4.0). Research ranking pipeline pipelines/esci.py remains separate.
- Web: /temporal.html local FastAPI workbench; hosted static browser-only explorer uses public artifacts, not the signed verifier.
- Regression: tests/test_temporal.py and existing tests. 
- Run: pip install -r requirements.txt; uvicorn commercegraph.api:app --host 127.0.0.1 --port 8000. Open http://127.0.0.1:8000/temporal.html. Demo proof key ephemeral per process. CG_MODE=production requires CG_TENANT_KEYS and CG_PROOF_KEY; do not deploy with actual private merchant data without tenant graph isolation and production trust controls.
