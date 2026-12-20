# Embeddable Widget & Lead-Capture Platform

A small multi-tenant API for creating contact widgets, embedding a versioned JavaScript form on another origin, and collecting validated submissions. It is a local capstone demonstration, not a hosted SaaS service.

## Run locally (PowerShell)

Requires Python 3.12 or newer.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m app.seed
.\.venv\Scripts\python.exe -m app
```

API docs: `http://127.0.0.1:8000/docs`. The seeded local owner keys are intentionally public demo values in `.env.example`; change them before using anything beyond a local demo. Owner requests use `X-Owner-Key`.

Serve the independent test page in a second terminal:

```powershell
py -m http.server 5174 --directory demo-site
```

Open `http://127.0.0.1:5174`, then confirm the contact widget loads through CORS. The seed script creates two demo tenants and one widget each. Alpha key: `local-demo-alpha-replace-me`; Beta key: `local-demo-beta-replace-me`.

## Main endpoints

| Endpoint | Purpose |
|---|---|
| `POST /owner/widgets` | Create a tenant-owned widget |
| `GET /owner/widgets` | List widgets for the authenticated tenant |
| `PATCH/DELETE /owner/widgets/{id}` | Update or deactivate a widget |
| `GET /owner/widgets/{id}/embed` | Get the one-line embed snippet |
| `GET /assets/widget.v1.js` | Versioned, cacheable widget bundle |
| `GET /public/widgets/{id}/config` | Public cached widget config |
| `POST /public/widgets/{id}/submissions` | Validate, rate-limit, store and queue notification |
| `GET /owner/submissions` | Tenant-scoped submission list |
| `GET /owner/dashboard` | Counts by widget and failed notification count |
| `GET /owner/notifications/failed` | Terminal notification failures |

Public submissions require an `Idempotency-Key`. The API checks JSON shape, configured required fields, field lengths and basic email syntax. It has a hidden honeypot, per-widget/IP sliding-window limit, body-size limit, best-effort two-provider geolocation, and persistent notification job rows with bounded retry. The default notification target logs locally. An HTTPS webhook can be enabled by setting a comma-separated administrator allowlist in `WEBHOOK_ALLOWED_HOSTS` and saving an allowlisted `https://` URL as the widget notification target. Redirects, URL credentials, HTTP, and hosts outside the allowlist are rejected. Geo failure does not discard a lead.

## Architecture and trust boundaries

FastAPI routes call Pydantic boundary schemas and SQLAlchemy persistence. Owner keys are SHA-256 hashed at rest; all owner reads filter through the tenant ID. IP addresses are HMAC hashed before storing rate-limit events. The public script reads config and posts to a separate API origin, then isolates its UI in a Shadow DOM. A honeypot and public input validation reduce basic spam; this is not a substitute for production abuse monitoring or a CAPTCHA. The SQLite database is suitable for a local demo only.

## 10x capstone concepts

| Program concept | Where it lives |
|---|---|
| API endpoints | `app/main.py`, with request/response schemas in `app/schemas.py` |
| Database | `app/models.py`, `app/database.py`, and `migrations/` |
| Authentication | `app/main.py` owner dependency and `app/security.py` key hashing |
| Background jobs | `app/main.py` queues notification work; `app/worker.py` processes retries |
| Caching logic | `app/main.py` sets immutable caching for the widget asset and a 60-second config cache |

These are five concepts from the capstone's core list; no swaps are used. The separate overview document is `assignment-notes/My 10x Solution - Vaibhav Tripathi.md`.

## Verification

Run `.\.venv\Scripts\python.exe -m pytest -q`. See `EVIDENCE.md` for the latest actual test output and manual cross-origin browser check. Alembic manages schema changes through the checked-in initial revision. Auto-create remains enabled for the local convenience path.

## Files

- `DESIGN.md` — initial scope and plan.
- `BUILDLOG.md` — implementation iterations and limits.
- `EVIDENCE.md` — actual test results and evidence still to capture.
- `capstone.yaml` — run commands and endpoint index.
- `.env.example` — local placeholders only; no credentials.
