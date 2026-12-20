# Build log

## 2026-12-20 — design and implementation

- Read the supplied capstone brief, chose the Python/FastAPI lane, and created this public repository before implementation. The first pushed commit was design and repository skeleton only.
- Built tenant-scoped widget CRUD, hashed owner keys, an embed snippet, cacheable widget bundle/config, cross-origin submission flow, field validation, body-size checks, honeypot, rate limiting, idempotency, A/B geolocation fallback, owner dashboard, and a persisted notification outbox with bounded retry.
- Added a second-origin static demo page, an Alembic initial migration, and five API tests. Actual result: 5 passed in 12.87s (see `EVIDENCE.md`).
- A test initially declared a 20,000-byte Content-Length while sending a two-byte body, causing the client to wait for missing bytes. Changed it to send an actual 20,000-byte body; the size-rejection test then completed.
- Test setup intermittently stalled in pytest Windows temp-directory symlink creation. Replaced the built-in temp-path fixture with a unique ignored local test folder and confirmed all five tests pass.
- AI assistance: used for initial design and code drafting, then ran tests and corrected mismatches and the body-size probe. The user should inspect the code and practice explaining the data model, tenant filters, CORS, and retry worker before presenting it.

## Known limits

- Default notification mode logs locally. Optional webhook delivery requires an administrator-managed HTTPS host allowlist; no email provider is configured.
- Browser-level widget rendering and second-origin form submission have not been captured yet; do this before submission.
- SQLite and in-process FastAPI background tasks are local-demo choices, not a production deployment architecture. There is no deployment or usage claim.
