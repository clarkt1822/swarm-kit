# Security standard (non-negotiable)

Every project built by the swarm follows this. Baseline: OWASP Top 10 and OWASP ASVS Level 2. When this file and a work order disagree, this file wins; flag the conflict.

## Secrets
- Never put secrets, keys, tokens or passwords in code, tests, docs, commits or logs.
- Read them from environment variables or a secret manager. `.env`-style files are git-ignored and never printed.
- Scan for secrets before every merge (gitleaks or similar).

## Input and output
- Validate every input on the server against a schema with an allowlist (types, lengths, formats). Client-side checks are for UX only.
- Database access uses parameterized queries or the ORM only. No string-built SQL.
- Never pass user input to a shell, `eval`, template compilers or file paths without strict validation.
- Encode output for its context (HTML, attributes, URLs, JSON) to prevent XSS.

## Authentication and sessions
- Use proven libraries or providers; never write our own crypto or auth.
- Passwords hashed with Argon2id (or bcrypt). Support MFA where users log in.
- Cookies: `Secure`, `HttpOnly`, `SameSite=Lax` or stricter. Tokens short-lived, rotated, revocable.
- Rate-limit login, signup, password reset and any expensive endpoint.

## Authorization
- Deny by default. Check permissions on the server on every request, per resource (no trusting IDs from the client).
- With Supabase or Postgres: row level security on every table, with explicit policies.
- Least privilege for services, database roles, API keys and agents.

## Data
- Collect only what is needed. Encrypt sensitive data at rest and always in transit (HTTPS only, HSTS).
- No personal data, secrets or full request bodies in logs. Errors shown to users never include stack traces or internals.

## Web and API hardening
- Security headers: Content-Security-Policy, X-Content-Type-Options, Referrer-Policy, frame-ancestors.
- CORS limited to known origins. CSRF protection on state-changing requests that use cookies.
- File uploads: type and size limits, stored outside the web root, never executed.

## Dependencies
- Lockfiles committed, versions pinned. Run `npm audit` / `pip-audit` (or equivalent) on every work order.
- No abandoned or unknown packages without the architect's sign-off in the design doc.

## The swarm's security gate
- Every design doc includes a short threat model: what's valuable, who might attack it, how.
- Every work order has filled-in Security notes.
- Builders code to this standard from the start. Security auditors check every change against it.
- **CRITICAL** findings block the work order until fixed and re-audited. **WARN** findings are tracked as follow-ups and reviewed by the inspector.
- Agents never run destructive commands, disable security checks, or weaken this standard to make a test pass.
