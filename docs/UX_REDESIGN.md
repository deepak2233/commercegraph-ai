# Decision Studio redesign

## Executed prompt
Act as a senior product designer, UX architect and full-stack engineer. Transform CommerceGraph into a professional and interactive commerce decision intelligence workspace with clickable knowledge graph, zoom/pan and accessible graph node list; guided scenarios and typed constraints; real historical price observations and range exploration; candidate scores and retrieval paths; linked facts, policy verdicts and signed verification where supported; side-by-side comparisons; session history; data provenance; responsive desktop/mobile navigation. Preserve the existing public datasets and backend/API behavior. Never invent a relationship, price, verified claim, certificate or commercial metric. Verify the main branch and deployed site.

## Implementation
- The interactive temporal workbench now serves both / and /temporal.html. The original v1 UI remains at /search.html.
- No external JS or font CDN dependency. Canvas visualizations render actual title-token, source, reference-price and co-purchase evidence, with accessible graph node buttons, pointer pan and zoom controls.
- Hybrid graph discovery in the browser uses the artifact-backed TF-IDF implementation and title/co-purchase indexes, with explicitly structured constraints and fail-closed material/stock checks. Browser mode is unsigned; local backend mode can verify independently re-evaluated HMAC certificates, which authorize discovery only.
- Historical monthly median price and observed price range chart, exact date/observation selection, six/twelve-calendar-month or all-history windows. Never represents continuous offer validity.
- Session replay uses bounded in-memory state, not persistent browser storage. Comparison is limited to two results from the same decision and retains policy status.
- Test real-artifact discovery and graph projection in tests/temporal-preview.test.mjs, existing browser engine in tests/preview.test.mjs, backend tests in tests/. Responsive layout uses CSS grid breakpoints. The static workbench uses the same local assets and bundle on Vercel.

No user login, live merchant action, private tenant graph or server credential is exposed by the public Vercel site.

Live desktop browser QA: initial hybrid search, comparison dialog, related-node evidence selection, chart range controls, blocked stock decision, and session replay verified. Actual mobile device-emulation was not available in the local browser runtime.
