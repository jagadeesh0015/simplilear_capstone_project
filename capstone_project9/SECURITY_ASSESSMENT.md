# Security Assessment

Initial Hands-on 7 baseline (before authentication):

| Area | Finding |
| --- | --- |
| Authentication | Confirmed missing: device and alert routes are public. |
| Authorization | Confirmed missing: device writes have no role checks. |
| Validation | Already protected: Pydantic checks device types, statuses, IPv4, and nonblank IDs/names. |
| SQL queries | Already protected against SQL injection through SQLAlchemy parameterized queries. |
| XSS | React escapes values by default; continue avoiding unsafe HTML. |
| Errors | Domain errors have generic responses; unexpected server logs require review. |
| Secrets | No authentication secret exists yet; signing keys must remain local and untracked. |
| Logging | Structured logs redact selected top-level sensitive keys; avoid logging bodies and nested secrets. |
| CORS | Requires review: the existing development frontend uses a Vite proxy and no CORS configuration. |

This is a local learning application, not a production security review.

## Hands-on 9 controls

- Authentication: Argon2 password hashes and 30-minute signed HS256 tokens with required subject, issued-at, and expiration claims. Unknown users follow a dummy-hash verification path; login failures are generic.
- Authorization: the active user and current role are loaded from SQLite on each request. Authenticated users can read inventory, alerts, analytics, and the read-only probe; only administrators can register or update devices. Missing or invalid tokens return 401; viewer writes return 403.
- Validation and errors: Pydantic validates types, status, IPv4, and nonblank fields. Validation responses omit submitted input values; login validation errors are generic. Password hashes are excluded from profile responses.
- SQL and XSS: SQLAlchemy parameterizes queries; React escapes displayed content and does not render unsafe HTML.
- Secrets and logging: the JWT key and demo passwords are local to ignored `.env`; request bodies, passwords, and tokens are not deliberately logged. Top-level sensitive field redaction remains a safety net, not permission to log bodies or nested secrets. Uvicorn may separately print uncaught exception details.
- CORS and headers: CORS allows only configured local frontend origins and required methods/headers. Responses include `nosniff`, `DENY`, and `strict-origin-when-cross-origin` headers.
- Browser: tokens and profiles live only in memory; logout and refresh clear browser access. The API remains the authorization boundary.

## Limitations

This local exercise uses HTTP and has no MFA, refresh tokens, immediate token revocation, password reset, or production rate limiting. A production deployment requires HTTPS, managed secrets, stronger operational controls, and an independent security review. Demo credentials must be chosen locally and never included in screenshots or shared logs.