# ADR-001: Server-side sessions, CSRF header and login controls

- Status: Accepted (implemented in Milestone 3 step 3; browser use covered in step 5)
- Date: 2026-12-03
- Settles: open item O-10 (session approach)

## Context

The design pack (`docs/design/05`, `10`) asks for authenticated admin and teacher access but leaves the session mechanism open (O-10: server-side cookie session or scoped token). The app is a single local Flask server with a React frontend. Biometric-related actions (consent, later enrollment and deletion) must be hard to hijack and must be revocable at once.

## Decision

- **Server-side sessions.** After login the server creates a random token (`secrets.token_urlsafe(32)`) and sends it in the cookie `attendance_sid` (HttpOnly, SameSite=Lax, `Secure` only when `SESSION_COOKIE_SECURE` is set). Only the SHA-256 of the token is stored, in the `sessions` table (`auth/sessions.py`).
- **Lifetime.** Idle timeout 30 minutes, absolute lifetime 8 hours (both configurable). Expired rows are deleted on the next login. A deactivated user (`users.is_active = 0`) cannot use an existing session.
- **CSRF.** Every `POST/PUT/PATCH/DELETE` needs the header `X-CSRF-Token`, compared in constant time with the token stored for that session. The token is returned by login and by `GET /api/auth/me`. The React app keeps it in memory only (not in localStorage or a cookie).
- **Login accepts JSON only** (415 otherwise), so a cross-site HTML form cannot submit a login.
- **Deny by default.** A `before_request` guard requires a session for every `/api` endpoint except `health.health` and `auth.login` (`auth/guards.py`). Role checks stay in the backend (see ADR-002).
- **Generic login failure.** Wrong password, unknown user, inactive user and over-long password all return `401 {"error":"invalid credentials"}`; an unknown username still runs one scrypt verification against a dummy hash.
- **Login limiter** (`auth/ratelimit.py`): 5 failures per username in 15 minutes, then `429` with `Retry-After`. It lives in memory.
- **Password rules** (`auth/passwords.py`): scrypt via `hashlib.scrypt` (N=2^15, r=8, p=1), stored as one string `scrypt$N$r$p$salt$hash`, constant-time compare, malformed hashes fail closed. Password length 12 to 128. Username 3 to 32 characters from `a-z 0-9 . _ -`, stored lower-case.

## Alternatives considered

- **JWT in localStorage or a cookie:** long-lived tokens are hard to revoke, and localStorage is exposed to XSS. Not needed for a single-server app.
- **Flask's signed-cookie session:** state sits in the browser and cannot be revoked server-side without extra work.
- **Argon2id:** stronger default, but needs an extra package. scrypt is in the standard library (design decision D-08).
- **No CSRF token, SameSite only:** SameSite=Lax alone was judged too thin for state-changing calls.
- **Persistent limiter table:** survives restarts, but more code for a single local instance.

## Consequences

- Logout and deactivation take effect immediately because the server owns the session.
- A stolen database does not give a usable cookie token (only its hash is stored). The CSRF token is stored in plain text in `sessions`, which is acceptable because it is useless without the matching cookie.
- The limiter resets on restart and lets someone lock a username out for 15 minutes (a nuisance attack).
- `SESSION_COOKIE_SECURE` is False because the app runs on plain `http://localhost`. HTTPS use is Plan, not tested.
- There is no password change or reset command yet.
- One scrypt hash took about 134 ms on the laptop (single run), which sets the login cost.

## Evidence/tests

- Laptop: 53 passed in 26.12s (step 4 run). `test_auth.py` (18 tests) covers: safe cookie and CSRF token on login, `Secure` flag when configured, identical failures with no cookie, JSON-only login, over-long password, lockout even with the right password, public health but deny by default, bad cookie, token not stored in plain text, logout destroys session, expired and idle sessions, deactivated user loses session, missing or wrong CSRF, audit rows without secrets.
- Laptop, curl: wrong password gave `401 {"error":"invalid credentials"}`, no cookie, `X-Request-ID` present.
- Sandbox only (not seen on the laptop): a Flask smoke test showed 401 without a session, 200 login with an HttpOnly cookie, 403 for POST without CSRF.
- Browser (admin only): login, logout, login page after logout (see handoff doc 4.7).

## Follow-up

- Plan: test session expiry during use in the browser; add a password change or reset command; decide whether the limiter should also consider source address; set `SESSION_COOKIE_SECURE` if HTTPS is ever used.
- The Flask development server is not a production server (README must say so).
