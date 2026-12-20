# Design brief: embeddable widget and lead capture

## Problem and user

Small businesses need a signup or contact form they can place on a website without building a form backend. A widget owner configures one form and receives validated submissions in a private dashboard API. The public visitor may be on a completely different website, so every request is treated as untrusted.

## Stack and scope

Python 3.12, FastAPI, Pydantic, SQLAlchemy, Alembic, SQLite for the local demo, and a plain JavaScript widget. The local customer page is served from a separate origin. The same SQLAlchemy schema can be used with PostgreSQL through an environment-provided database URL.

Core scope is one contact/signup widget with configurable text fields, email, and a submit button. The capstone demonstrates the public request path and tenant isolation; it does not need a production hosted service.

## Data model

- **Tenant:** owner account boundary and display name.
- **OwnerKey:** a hashed API key, tenant ID, created/revoked timestamps. Raw keys are shown once by the local seed/tooling flow and are not stored.
- **Widget:** tenant ID, public UUID, title, description, allowed field definitions, button label, active flag, version, timestamps.
- **Submission:** tenant and widget IDs, validated field JSON, page URL, HMAC-hashed client IP, optional country/city, idempotency key, timestamp.
- **NotificationJob:** submission ID, status, attempt count, retry time, and last error. One row per submission; failed final attempts are logged and visible to the owner.

Indexes: owner-key hash (unique), widget public UUID (unique), widget tenant ID, submission widget/created time, tenant/created time, and unique widget/idempotency-key. Every owner query filters by the authenticated tenant.

## Request paths and API surface

1. **Owner path (API-key authenticated):** `POST/GET /owner/widgets`, `GET/PATCH/DELETE /owner/widgets/{id}`, `GET /owner/widgets/{id}/embed`, `GET /owner/submissions`, and `GET /owner/dashboard`.
2. **Customer site path (public, cached):** `GET /assets/widget.v1.js` serves a versioned bundle with long immutable caching; `GET /public/widgets/{id}/config` returns the small public widget config with a short cache lifetime.
3. **Visitor path (public, CORS):** `POST /public/widgets/{id}/submissions`. Validate size and each configured field before storage; require an idempotency key; rate-limit by widget and client IP; reject filled honeypots; try geo provider A then B with timeouts; store successfully even if both providers fail; enqueue a notification job after commit.

Public paths allow cross-origin `GET`, `POST`, and `OPTIONS` with only required headers. Owner routes require a valid key, enforce tenant ownership in the database query, and return 404 for another tenant's IDs.

## Layer sketch

`HTTP routers → Pydantic boundary schemas → services (ownership, limits, spam, geo, submission) → SQLAlchemy repositories/models → SQLite/PostgreSQL`.
The widget bundle and second-origin HTML fixture exercise the real browser/CORS path. A small worker polls notification jobs, retries failures with bounded backoff, marks terminal failures, and logs an alert. Notification delivery is non-critical and never changes the already-committed submission response.

## Explicit non-goals

No billing, hosted customer accounts, real CDN/domain, drag-and-drop editor, CAPTCHA, production email provider, or real-time dashboard. Geo lookup is best-effort; private/local IPs have no real location. The dashboard is a small authenticated JSON/table view, not a frontend product.

## Acceptance proof plan

`EVIDENCE.md` will contain real command output for CRUD/auth/tenant isolation, one-line embed and cache headers, second-origin rendering and CORS preflight, malformed/oversized payload rejection, rate limit and honeypot, provider fallback/all-down success, idempotent retry, and notification retry/final alert. No claim will be marked complete until its output is captured.
