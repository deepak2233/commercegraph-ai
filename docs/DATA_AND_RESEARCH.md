# Public data, provenance and research

| Dataset | Author/source | Purpose | License/access | Executable status |
|---|---|---|---|---|
| UCI Online Retail II | Daqing Chen, DOI 10.24432/C5CG6D | Historical catalog, transactions, temporal basket recommendations | CC BY 4.0 | Download, validation, catalog, recommendation benchmark |
| Amazon ESCI | Amazon Science, 2022 | Multilingual judged-pair ranking | Apache-2.0 repository; review NOTICE | Official split supervised benchmark |
| Criteo Uplift v2.1 | Criteo AI Lab | Research-only treatment effect modeling | CC BY-NC-SA 4.0 | Local CSV research benchmark; no commercial training |
| Fashionpedia | Fashionpedia Consortium | Expert taxonomy/attributes | CC BY 4.0 annotations/ontology; separate image terms | Reference, not imported |
| ModCloth / RentTheRunway | UCSD recommender datasets | Fit modeling research | Public downloads; commercial permission not established | Reference, not imported |
| H&M Personalized Fashion | H&M Kaggle competition | Fashion recommendations | Account/competition conditions | Reference, not imported |
| WebShop | Princeton researchers | Simulated environment with real catalog data | Review source license | Reference only |

Primary sources:
- UCI: https://archive.ics.uci.edu/dataset/502/online+retail+ii
- Citation: Chen, D. (2012). Online Retail II [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D
- ESCI: https://github.com/amazon-science/esci-data (see LICENSE and NOTICE)
- Shopping queries benchmark: https://www.amazon.science/code-and-datasets/shopping-queries-dataset-a-large-scale-esci-benchmark-for-improving-product-search
- Criteo: https://ailab.criteo.com/criteo-uplift-prediction-dataset/ and https://huggingface.co/datasets/criteo/criteo-uplift
- Fashionpedia: https://fashionpedia.github.io/home/data_license.html and https://arxiv.org/abs/2004.12276
- UCSD: https://mcauleylab.ucsd.edu/public_datasets/amazon_demo/
- H&M: https://www.kaggle.com/competitions/h-and-m-personalized-fashion-recommendations
- WebShop: https://webshop-pnlp.github.io/

## Research-to-design mapping
- [Amazon COSMO](https://www.amazon.science/publications/cosmo-a-large-scale-e-commerce-common-sense-knowledge-generation-and-serving-system-at-amazon): user-centric commonsense knowledge for search navigation; informs intent/use-case ontology. No claimed reproduction of Amazon's proprietary pipeline.
- [Amazon ESCI](https://arxiv.org/abs/2206.06588): exact/substitute/complement/irrelevant grading; informs official split judged-pair benchmark.
- [Fashionpedia](https://arxiv.org/abs/2004.12276): fashion category, part and attribute relationships; ontology extension.
- [SHACL](https://www.w3.org/TR/shacl/): declarative graph constraints. Ontology files included; runtime evaluator independently enforces explicit facts, no SHACL execution claim.
- [Criteo uplift research](https://ailab.criteo.com/criteo-uplift-prediction-dataset/): randomized treatment and uplift benchmark. Subsampling and anonymized features mean original population effect and customer context are not inferable.
- [Tau-Bench](https://arxiv.org/abs/2406.12045): multi-turn tool interaction and policies; informs action tests.
- [Evo](https://getevo.ai/), [Constructor](https://constructor.io/), [True Fit](https://www.truefit.com/): competing public product positioning. CommerceGraph's differentiator is a testable combination of outcome-aware evidence and safe constraints, not a claim that any competitor lacks these.

## Observed UCI run
Historical source 2009–2011, 1,067,371 original rows. Cleaned eligible 1,055,161, 4,634 catalog items after excluding non-product codes and requiring at least three positive transaction lines. Source ZIP SHA-256: 572e36277c2390fbfde10664750731e0a86f55e33470d91919085f0408e67bfb. Prices are median historical positive transaction prices. The cancellation-line proxy includes cancellation invoice prefix or negative quantity; it is not item return probability. Aggregated product titles and statistics adapted from UCI, CC BY 4.0. Customer IDs and invoice IDs are not exported.

Data cannot establish current stock, vendor policy, fit, delivery, merchant profitability or individual customer outcomes across datasets. Data-derived artifacts must not be confused with live data. No unverified events are used for automatic model updates.

## V2 extra materialization
66,500 monthly observed price aggregates from 1,036,542 positive lines, source hash as above. The reference never equates monthly observations with live offers. The graph stores source, evidence class, valid interval, and recorded/knowledge time; correction tests use fictional assertions only. See [startup architecture](STARTUP_ARCHITECTURE.md).
