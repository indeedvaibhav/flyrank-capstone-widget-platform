# FlyRank Capstone: Embeddable Widget & Lead-Capture Platform

An embeddable signup/contact widget with an authenticated owner API and a hardened public submission path. **Implementation status: design only; build not started.**

## Architecture

```text
Owner (API key) ──> Widget CRUD / embed snippet ──> tenant-scoped database
Customer page ──> cached versioned JS ──> public widget config
Visitor ──> CORS + validation + limits + honeypot ──> geo fallback ──> submission row
                                                               └──> retryable notification job
Owner ──> submissions and dashboard stats (tenant-scoped)
```

The full one-page plan is in `DESIGN.md`.

## Local setup

Prerequisites: Python 3.12+.

1. Copy `.env.example` to `.env` and set local demo owner keys.
2. Install dependencies: `python -m pip install -r requirements.txt`.
3. Apply migrations: `alembic upgrade head`.
4. Seed two isolated demo tenants: `python -m app.seed`.
5. Run the API: `python -m app`.
6. Serve `demo-site/` on a second local port and open the generated embed snippet to verify cross-origin rendering and submission.

Exact commands will be kept in sync with the checked-in manifest and demonstrated in `EVIDENCE.md`.

## API documentation

When running locally, the interactive API reference is at `/docs`. The planned endpoints and behaviors are in `DESIGN.md`.

## Limitations

Local demonstration only; no hosted service or CDN. Geolocation is best-effort and may be empty for private IPs. The notification worker is a small local background worker, not a distributed queue. No AI is used, so no model cost is incurred.

## Project files

- `DESIGN.md` — scope, data model, API, layers, non-goal, and proof plan.
- `capstone.yaml` — machine-readable run/seed/API manifest.
- `EVIDENCE.md` — real outputs for each requirement.
- `BUILDLOG.md` — honest implementation and AI-assistance log.
- `.env.example` — safe placeholders only.
