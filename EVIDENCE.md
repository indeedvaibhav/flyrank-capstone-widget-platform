# Acceptance evidence

Status: design phase. No runtime claims have been verified yet.

Paste real command output under each item as it is implemented. Do not replace this with expected output.

- [ ] Authenticated widget CRUD and unauthenticated rejection
- [ ] Tenant A cannot read/update/delete tenant B's widgets or submissions
- [ ] One-line embed snippet, versioned bundle and cache headers
- [ ] Widget rendered and submitted from the second-origin demo page
- [ ] Correct CORS preflight; malformed and oversized JSON rejected with 4xx
- [ ] Rate limiting returns 429; ordinary request works afterward
- [ ] Honeypot blocks a bot-style payload
- [ ] Provider A failure falls back to provider B; both down still stores
- [ ] Notification failure is retried and terminal failure is logged/visible
- [ ] Idempotency key prevents duplicate submission on retry
- [ ] Dashboard counts and geo breakdown are tenant scoped
- [ ] Migrations and fresh-machine setup command work
