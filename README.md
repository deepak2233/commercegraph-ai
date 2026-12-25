# CommerceGraph AI

**Evidence-aware commerce decision intelligence.** A reproducible engineering reference built on actual publicly available retail data, not an LLM wrapper. It retrieves historical products, checks explicit constraints, produces provenance-backed decisions, prevents unsupported promises, audits actions, and evaluates basket recommendations separately from supervised search research.

![Status](https://img.shields.io/badge/status-reference%20implementation-teal) ![Python](https://img.shields.io/badge/Python-3.12-blue)

## CommerceGraph 2.0: Proof-carrying temporal intelligence

The v2 reference now materializes indexed, persistent bitemporal property-graph facts from the licensed historical catalog, basket edges and actual monthly price observations. Graph traversal participates in retrieval, typed constraints query evidence, and a separate recomputation function verifies short-lived HMAC-signed discovery certificates. It does not infer verified material from a title, price validity from a monthly aggregate, or compatibility from shared baskets.

**[Startup architecture and full HLD/LLD](docs/STARTUP_ARCHITECTURE.md)** · [Implementation master prompt](docs/MASTER_PROMPT.md) · [Temporal browser workbench](https://commercegraph-ai.vercel.app/temporal.html)

The hosted workbench is a browser-only historical explorer; signing, knowledge-time storage, and server-side verification require the locally run FastAPI service. Proofs never authorize an external action. No merchant integrations or causal revenue estimates have been validated.

## Quick start
```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\\Scripts\\activate
python -m pip install -r requirements.txt
uvicorn commercegraph.api:app --host 127.0.0.1 --port 8000
```
Open **http://127.0.0.1:8000** or **http://127.0.0.1:8000/temporal.html** (v2). API documentation: **http://127.0.0.1:8000/docs** in demo mode. No API key or cloud account is needed in local demo mode. A fresh clone runs against the attributed, compressed historical catalog and recommendation artifacts in [data/demo](data/demo/README.md). No original transaction download is required. Regenerate them separately with `python -m pipelines.retail` and `python -m pipelines.recommend` to reproduce the pipelines. Regenerate monthly history with `python -m pipelines.temporal` after obtaining the original UCI ZIP.

Try:
- `vintage ceramic mug` — actual historical catalog retrieval
- `ceramic mug under £3` — blocked until historical price filtering is explicitly accepted
- `ceramic mug in stock` — blocked because stock evidence is absent
- `mug without handle` — requires clarification
- Inspect a returned item, view evidence graph and related historical basket items, click Explain or Reserve. Reservation and external actions are blocked.

## Interactive hosted research preview

**[Launch the live CommerceGraph Decision Studio](https://commercegraph-ai.vercel.app)**

The home page is the interactive Decision Studio: guided graph discovery scenarios, candidate selection and comparison, a zoomable/pannable evidence network, actual monthly price charts with observation selection, fact and policy tabs, and in-memory session replay. The earlier search and ledger UI is still available at /search.html. The static demo uses the same historical aggregates, a browser implementation of hybrid retrieval and graph constraints, and local session-memory decisions. It does not send queries to a server, use the FastAPI SQLite ledger, or execute commerce actions. This is a portfolio preview, not a hosted production API.

Build locally: `node scripts/build-preview.mjs`, then `python -m http.server 8080 --directory dist`. Vercel can build the static site directly using the included configuration.

## Architecture
```mermaid
flowchart LR
  DATA[Public datasets] --> ETL[Validated ingestion]
  ETL --> IDX[Historical product index]
  ETL --> REC[Temporal basket model]
  Q[Query] --> API[FastAPI]
  API --> IDX
  IDX --> CON[Evidence and policy constraints]
  CON --> R[Ranked eligible candidates]
  CON --> C[Clarify / abstain]
  R --> L[(Decision ledger)]
  C --> L
  R --> ACT[Policy action check]
  ACT --> L
  REC --> API
  API --> UI[Decision Studio]
```
See [v2 startup system design](docs/STARTUP_ARCHITECTURE.md), [v1 reference system design](docs/ARCHITECTURE.md), [data and research](docs/DATA_AND_RESEARCH.md), [master prompt](docs/MASTER_PROMPT.md) and [ontology](ontology/commerce.ttl).

## Real data and training
UCI Online Retail II (Chen, D., CC BY 4.0, DOI 10.24432/C5CG6D): 1,067,371 source rows, 1,055,161 cleaned rows, 4,634 eligible historical products in the verified run. No live prices, stock, delivery, true return labels or commercial effect estimates.

```bash
# Separate supervised ranking benchmark; Amazon LFS artifacts ~1.1 GB.
git lfs install
git clone https://github.com/amazon-science/esci-data.git data/raw/esci-repo
python -m pipelines.esci --data data/raw/esci-repo/shopping_queries_dataset --max-queries 3000
# Separate noncommercial uplift research, after downloading Criteo source under its terms:
python -m pipelines.uplift --csv /path/to/criteo-research-uplift-v2.1.csv.gz
```
ESCI supervised Ridge is evaluated on official held-out judged pairs. It is separate from the UCI index. Criteo is research-only, not part of commercial serving. No fabricated cross-dataset joins or live business metrics.

## Verified results

| Experiment | Baseline | Model |
|---|---:|---:|
| ESCI judged-pair NDCG@10 | 0.8096 | 0.8139 |
| UCI temporal basket Recall@10 | 0.0341 | 0.1024 |

See [evaluation report](docs/EVALUATION.md) for exact split, scope, limitations and local HTTP results.

## Tests and local container
```bash
python -m unittest discover -s tests -v
node --check web/app.js
node tests/preview.test.mjs
node tests/temporal-preview.test.mjs
node scripts/build-preview.mjs
mkdir -p data/runtime
# Ensure the non-root container UID 10001 can write data/runtime.
docker compose up --build
```
Container image excludes raw data; Compose uses the bundled historical catalog and mounts writable runtime. CI includes synthetic unit fixtures and a smoke test on the attributed, bundled historical data.

## Safety and deployment
Demo binds to localhost. CG_MODE=production requires a JSON map of API keys (32+ random chars) to tenant identifiers in CG_TENANT_KEYS and a persistent 32-byte or longer CG_PROOF_KEY; use a secrets manager, HTTPS, gateway request limits, rate limiting and separate merchant infrastructure. Public research catalog shared; ledger tenant-isolated. This is **not enterprise production-ready**: no live connectors, signed webhooks, HA, comprehensive multitenant catalog authorization, real refunds, current prices, full multilingual understanding or actual causal revenue validation. No sensitive client data should be loaded into the demo. See architecture for rollout and SLO design, and [security threat model](docs/SECURITY.md).

## Repository layout
```
commercegraph/    typed requests, retrieval, constraints, API, ledger
pipelines/        real dataset preparation, basket model, ESCI/uplift benchmarks
ontology/         proposed RDF vocabulary and SHACL constraints
web/              responsive same-origin decision studio
data/demo/        compressed attributed historical research artifacts
tests/            regression tests
docs/             HLD, data sources, research & engineering brief
.github/workflows/  test CI
```

## Attribution
Historical catalog artifacts are adapted from Chen, D. (2012), Online Retail II, UCI ML Repository, [DOI 10.24432/C5CG6D](https://doi.org/10.24432/C5CG6D), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Source prices are GBP historical transaction values. Original code is provided as a portfolio reference; upstream data have their own licenses.
