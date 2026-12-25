# Verified evaluation | 2026-12-26

Actual results from locally executed data pipelines, not simulated metrics. Computed from public datasets. No business revenue, actual return prediction or profit uplift is claimed.

| Experiment | Baseline | Reference model | Scope |
|---|---:|---:|---|
| Amazon ESCI NDCG@10 | 0.809575 | 0.813930 | 3,000 train queries, 3,000 test queries, US locale, judged pairs, 67,689 train pairs and 63,164 test pairs |
| UCI Recall@10 | 0.034130 | 0.102436 | 28,488 train baskets, 6,646 test baskets, 6,498 eligible test baskets; cutoff 2011-09-01 |
| UCI extraction | 1,067,371 source rows | 1,055,161 eligible rows, 4,634 catalog products | Validation, median historical price and cancellation-line proxy |
| Regression tests | — | 16/16 passed | Synthetic test fixtures only, source pipelines tested with tiny fixtures |
| Local HTTP smoke | — | 40 requests at concurrency 8; p50 443.27ms, p95 816.42ms | Includes per-request new HTTP client creation; not a scalable production benchmark |

ESCI source LFS object checksums verified: examples 4a735b693b4a424a6fc67f5be6e4c811495c488bbf66d02a602d308b2744263a (2,621,288 rows); products 25124442d064d64b26f74082d6fa09438d679efc0c183cf28d19064a2b65a265 (1,814,924 rows). Benchmark intentionally caps each official split at 3,000 query groups; complete groups retained. Baseline word overlap; Ridge uses overlap, Jaccard and substring features. The model is not neural semantic search or trained on clicks.

Basket co-occurrence uses training-period normalized joint baskets only. One deterministic seed per eligible test basket, known-item subset, 10 recommendations, popularity fallback in the benchmark. Serving endpoint reports only explicit training-period supported neighbors; no hidden popularity fallback. The evaluation is basket completion, not personalized recommender performance.

UCI cancellation proxy is descriptive and is not actual return probability. No causal model was used for serving. Criteo research script provided, not run or used in commercial serving.

Local API verified on historical real catalog: successful relevance results, historical budget opt-in, blocked live inventory, and zero-result queries. JS syntax checked. Browser screenshot/UI interaction not fully verified: Chromium binary unavailable; browser download failed. Docker configuration and GitHub Actions included but not executed in this environment. No guarantee of production reliability or security compliance.

Raw benchmark files not redistributed. Review [data provenance](DATA_AND_RESEARCH.md). Machine-readable reports in [results](results/).

## V2 temporal-graph reference
See [measured local smoke report](results/temporal_smoke.json). Actual reference graph contains 155,482 materialized facts: 4,634 historical titles, 4,634 historical reference prices, 20,891 title tokens, 58,823 co-purchase adjacency edges, and 66,500 monthly price observations. The monthly artifact covers 1,036,542 positive transaction lines after SKU filtering. Example 21066: December 2009 median GBP 0.38 (8 lines); January 2010 median GBP 1.25 (7 lines). These are observed monthly aggregates, not exact offer changes.

Local warm TestClient smoke for "vintage mug": 100 lexical candidates + 100 graph candidates -> 165 unique candidates, including 65 graph-only. First result SKU 21066. No relevance gain can be inferred from candidate count. Explicit graph traversal from SKU 21066 yields 18 observed co-purchase candidates with no lexical candidates; highest score SKU 21067. Verification succeeded on discovery certificates, but external actions remained disabled. Explicit material and stock requirements blocked where no verified evidence existed. Tests for temporal replay, corrections, tampering, expiry, tenant mismatch and no promotion of titles to verified attributes are regression fixtures, not measured production violation rates. 25 Python tests passed in the local run. This is not an online latency or quality benchmark. A graph/text relevance ablation needs suitable judged data mapped to the same graph and is not yet performed.
