# Acceptance evidence

## Automated checks

Command: `.\.venv\Scripts\python.exe -m pytest -q`

Actual result (2026-12-20): **6 passed, 1 warning in 7.57s**. The latest rerun completed with the same result. The suite covers:

- owner auth, widget creation, and tenant A/B isolation;
- versioned bundle, config cache, CORS preflight, field validation and >16 KiB body rejection;
- honeypot, idempotent retry, geo fields, and tenant-scoped dashboard;
- per-IP/widget rate limiting and saving a lead when geolocation is unavailable;
- notification retry, terminal failed state, owner visibility, and HTTPS/host allowlist enforcement for webhook delivery.

One Starlette deprecation warning was emitted for `anyio.abc.BlockingPortal`; no test failed.

## Migration

An initial Alembic revision is checked in at `migrations/versions/5bb1dc5aee56_create_lead_capture_schema.py`. Verified command: `.\.venv\Scripts\alembic.exe upgrade head` against a fresh SQLite URL created all six tables and indexes.

## Manual evidence still needed

- Open `http://127.0.0.1:5174` with the API on port 8000 and capture the widget rendered and submitted from the second-origin page.
- Capture the owner dashboard and a tenant isolation request in `/docs` (use demo credentials only on localhost).
- Review the source and explain owner-key hashing, tenant filters, the idempotency constraint, and notification retries in your own words.
- No public deployment, real email delivery, or remote-phone test is claimed. This capstone can be assessed locally; public hosting was not part of the brief.
