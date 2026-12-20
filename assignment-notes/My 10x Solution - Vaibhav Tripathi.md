# My 10x Solution — Vaibhav Tripathi

## Problem and 10x goal

Small organizations often need a contact form on an existing website but do not have a backend developer available to build and maintain a custom form integration. Embeddable Widget & Lead-Capture Platform provides a reusable widget and API so an owner can configure a form once and place it on a separate site. This repository contains a local demonstration with seeded tenants and widgets; it is not a hosted SaaS service.

**10x goal:** reduce the setup effort for adding a validated contact form by a factor of ten compared with commissioning a one-off form integration. This is a target, not a measured result: the project does not currently have before-and-after timing evidence, so the 10x improvement is not claimed as proven.

**User:** a small-site owner who wants to manage a contact widget and receive its submissions; the public visitor who fills in the embedded form.

**Scope:** create/manage a widget; render it from another origin; validate and persist submissions; queue a notification and expose owner-scoped submission/reporting endpoints.

**Non-goal:** production hosting, real customer data, payments, or a complete spam-prevention service.

## How it works

The backend is a FastAPI application. An owner sends an `X-Owner-Key` header to protected widget-management and reporting endpoints. The application hashes the key before checking it against the database and filters owner reads by tenant. A site embeds the versioned JavaScript widget with a widget ID. The script fetches public widget configuration, displays the configured fields inside a Shadow DOM, and posts form values to the API. The API validates the payload, applies size and rate limits, stores the submission, then queues a notification job. In the local demo, the notification target logs the message; an allowlisted HTTPS webhook can be configured for a test integration.

The app uses SQLite and SQLAlchemy for tenants, keys, widgets, submissions, rate-limit events, and notification jobs. Notification work runs after the submission request and retries a bounded number of times. The widget script uses immutable caching headers; public widget configuration has a short cache lifetime so the browser can reuse it while configuration changes remain visible. A seed script creates two demo tenants and widgets. The tests cover tenant isolation, validation, rate limits, cache headers, notification retries, and webhook URL restrictions.

## Program concepts implemented

| Concept | Where it is implemented |
|---|---|
| API endpoints | `app/main.py`: owner CRUD, public widget config/submission, dashboard, and failed-notification routes. Pydantic schemas validate request boundaries. |
| Database | `app/models.py`, `app/database.py`, `migrations/`: persisted tenants, hashed owner keys, widgets, submissions, and jobs. |
| Authentication | `app/main.py` and `app/security.py`: `X-Owner-Key` authentication, SHA-256 key hashing, and tenant-scoped queries. |
| Background jobs | `app/main.py` queues notification work; `app/worker.py` performs bounded retries and records terminal failures. |
| Caching logic | `app/main.py`: immutable cache headers for the versioned widget asset and `max-age=60` for public widget configuration. |

All five concepts come from the capstone’s core concept list; no swaps are used.

## Run it locally

From the public repository [indeedvaibhav/flyrank-capstone-widget-platform](https://github.com/indeedvaibhav/flyrank-capstone-widget-platform), use PowerShell with Python 3.12 or newer:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m app.seed
.\.venv\Scripts\python.exe -m app
```

In another PowerShell window, serve the cross-origin demo page:

```powershell
py -m http.server 5174 --directory demo-site
```

Open `http://127.0.0.1:5174` and submit the seeded Demo Alpha contact widget. API documentation is at `http://127.0.0.1:8000/docs`. The seed owner keys are demo-only values in `.env.example`; do not use them outside a local demo. The repository README and `EVIDENCE.md` contain endpoint details and the latest test status.
