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
