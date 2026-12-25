# Threat model and operational boundaries

Reference demo intentionally does not issue real refunds, discounts, reservations or delivery promises. Public research catalog is shared; tenant identity derives from server-side key mapping for production mode, and ledger queries are tenant scoped. Only local trusted use is appropriate for demo without authentication.

| Threat | Reference guard | Required before merchant production |
|---|---|---|
| Secret leakage | No secrets committed, optional env keys, no browser persistence | vault, rotation, scopes, short-lived service identity |
| Cross-tenant access | Key-to-tenant mapping + composite IDs and predicates | tenant-specific catalog index, Postgres RLS, penetration testing |
| SQL injection | Parameterized values; fixed tables | RLS, least privilege service DB user |
| Browser XSS | textContent rendering, CSP, same-origin endpoints | dependency audit, frontend security testing |
| Unauthorized tool use | Action allowlist, explain-only, no external execution | merchant signed policy, approval and scoped audited adapters |
| Replayed requests | transactional idempotency keys with hash checks | expiry, replay windows and distributed dedup |
| Data misuse | customer IDs omitted; source license boundaries | DPA, consent, retention/erasure, region restrictions |
| Denial of service | bounded API fields/counts, declared body-length check | reverse proxy including chunked size cap, rate limits, auth quotas |
| Tampering | SHA256 decision digest | external append-only log or signed chain and backups |
| Untrusted feedback | never auto-trains | signed merchant webhooks, quarantine and lineage checks |
| Supply chain | CI and version ranges | locked transitive dependencies with hashes, SBOM, scans, patch SLA |

The reference has no merchant integration, no verified financial operations and no formal compliance certification. Do not publicly expose demo mode. A container smoke test is not a security audit; Docker run was not assumed without verifying it. No protected business logs or credentials are bundled.
