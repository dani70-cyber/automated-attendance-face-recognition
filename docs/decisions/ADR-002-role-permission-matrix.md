# ADR-002: Role permission matrix (admin and teacher)

- Status: Accepted (backend implemented and unit-tested; teacher role checked in the browser and by a forbidden request on 2026-12-05)
- Date: 2026-12-03 (evidence updated 2026-12-05)

## Context

The design pack names two roles but does not fix which role may do what. Student records, consent records and later biometric data need the narrowest access that still lets a teacher run a class.

## Decision

Permissions are checked in the backend with `@role_required(...)` on each route (`auth/guards.py`); a teacher also gets a resource-scope check on class sessions.

| Resource | Admin | Teacher |
|---|---|---|
| Users | list, create | none |
| Students | list, create, edit, deactivate | list, view |
| Consents | grant, withdraw, read | none (sees only a status on the student) |
| Courses | list, create, edit | list |
| Class sessions | list, create, change status of any | list, create, change status only of own (`created_by`) |

- No endpoint deletes data (deletion belongs to the Milestone 6 workflow).
- A teacher cannot read consent history, only the status on the student record.
- Session status moves only `scheduled -> open`, `open -> closed`, `scheduled -> closed`; `closed` is final (`409` otherwise).
- Sensitive actions write audit events (actor, action, outcome, request ID) with no passwords, names or request bodies.

**Frontend (plain React, no router, no UI library; `App.jsx` tabs):** status buttons are shown only to an admin, or to the teacher who created the session (`created_by`), and are hidden otherwise. This is for usability only. The backend decides every request.

## Alternatives considered

- **Role only, no owner check:** simpler, but a teacher could close another teacher's session (an IDOR).
- **Fine-grained permission table:** more flexible, too heavy for two roles.
- **Hiding buttons as the only control:** rejected; the UI is not a security boundary.
- **UI library (O-12):** not used, to keep dependencies and license checks small.

## Consequences

- Teachers cannot see consent details, which limits exposure of consent records.
- A teacher account can only be created through `POST /api/users` (curl); there is no users screen.
- No course title editing and no pagination yet.
- The matrix has to be extended in M4 to M6 (enrollment, review queue, correction, export, deletion), each with its own tests.

## Evidence/tests

- Laptop: 53 passed in 26.12s. `test_auth.py`: teacher forbidden on admin endpoints. `test_directory.py`: teacher can list but not change students, teacher cannot record or read consents, admin manages courses and teacher only reads, teacher changes only own sessions, session status rules, audit rows without personal details.
- Browser, admin `dani07`: students, consent grant and withdraw, courses, class session `open` then `closed` with no buttons left. Admin sees Open and Cancel on every scheduled session.
- Browser, teacher `teacher1` (account created with `POST /api/users`; the `teacher1 (teacher)` label is visible in the screenshots): Students tab is a read-only list with a consent badge and no create, edit, deactivate or consent controls. Courses tab is a read-only list. Class sessions tab shows the create form. On a scheduled session created by admin, no action buttons are shown; closed sessions show none either.
- Forbidden request (PowerShell, logged in as `teacher1`): `PATCH /api/class-sessions/3` with `{"status":"open"}` on a session with `created_by = 1` (admin) returned **HTTP 403**. The session was `scheduled` before the request. A later screenshot (5 Dec, 3:05 AM) still shows that session as `scheduled`, with no buttons for the teacher.
- **Not tested (Plan):** a teacher changing the status of their own session was not recorded as evidence; student/course deactivate and activate; session expiry while using the app.

## Follow-up

- Record a teacher opening and closing their own session, and deactivate/activate checks, if time allows.
- Add a users screen only if time allows (P1).