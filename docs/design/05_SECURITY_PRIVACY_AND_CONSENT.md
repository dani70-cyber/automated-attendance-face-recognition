# 05 — Security, Privacy and Consent

## 1. Security posture

This is a classroom prototype handling biometric information. It must use layered controls and must not be described as production-ready or spoof-proof.

## 2. Authentication

- Admin/Teacher accounts are created by an authorized setup process.
- Hash passwords using Python `hashlib.scrypt` with a unique random salt and appropriate work factor supported by the environment.
- Store algorithm and parameters so hashes can be verified/migrated.
- Compare derived hashes safely.
- Use generic login errors to avoid username enumeration.
- Apply a modest login rate limit / backoff.
- Never store or log plaintext passwords.

For a browser app, choose one session approach and document it:
- Prefer server-side sessions with an unpredictable session identifier in an HttpOnly, SameSite cookie; use Secure when served over HTTPS.
- Protect cookie-authenticated state-changing requests with CSRF defenses.
- If a token approach is chosen instead, document expiry, storage, revocation and XSS exposure. Do not store long-lived bearer tokens in localStorage.

## 3. Authorization

- Backend checks role and resource scope on every protected endpoint.
- Admin and Teacher permissions are explicit.
- Deny by default.
- Frontend route guards are usability only, never authorization.
- Test both allowed and forbidden operations.

## 4. Input and API protection

- Validate JSON schema, identifiers, enum values and date/time formats.
- Validate image MIME type using content inspection where practical; do not trust filename or browser-supplied MIME alone.
- Limit upload bytes, pixel dimensions, number of frames and total request time.
- Reject decompression bombs, malformed images and unsupported formats.
- Parameterized SQL only.
- Return safe error messages; detailed tracebacks stay in local developer logs and must not contain secrets/biometrics.
- Apply request timeouts and bounded retries.
- Use CSRF protection if cookie sessions are used.
- Restrict Vite/Flask origins to localhost development origins; no wildcard CORS.
- Bind Flask to loopback for local-only use unless a controlled LAN demonstration is explicitly approved.

## 5. Biometric encryption

- Face embeddings are sensitive biometric data even when they cannot be viewed as photographs.
- Encrypt embeddings with AES-256-GCM using a maintained `cryptography` implementation.
- Use a fresh unique nonce for every encryption under a given key.
- Keep the 32-byte key in an environment variable or local secret file outside Git; never place it in SQLite or frontend code.
- Include a key version identifier to support future rotation.
- Fail closed if the key is missing, malformed or incorrect.
- Do not log plaintext embeddings or encryption material.
- Restrict file permissions for local database and secret files.
- Backups must receive the same protection as the original database.

## 6. Raw image policy

Default: process camera frames in memory and discard them after processing. Do not retain raw faces just because they are convenient for debugging.

If retaining consented images for the assignment dataset:
- Obtain explicit written consent.
- Store only in a local protected directory outside Git.
- Use pseudonymous participant IDs.
- Record purpose, collection date, conditions and consent reference in a manifest.
- Restrict access and retention.
- Never upload class faces to a public notebook or third-party API.
- Use synthetic/blurred/redacted examples in documentation where possible.

## 7. Consent requirements

The participant-facing form must explain:
- Project purpose and that attendance support uses face detection/recognition.
- What is collected: face images/video frames for agreed dataset use and derived face embeddings.
- Where data is stored (local machine) and who can access it.
- Whether images are retained or only embeddings are retained by the running application.
- Retention end date or duration.
- How to withdraw consent and request deletion.
- That participation is voluntary and what non-biometric/manual alternative is available, if applicable.
- That results can be wrong and manual correction is possible.
- Whether any data is used for benchmark/research evaluation.
- Contact/institutional contact process.

Do not enroll a person without a recorded consent grant. Do not imply consent is freely given if there is pressure or no meaningful alternative; follow institutional guidance.

## 8. Audit and logging

Log:
- Login success/failure (without password).
- User/role changes.
- Enrollment, withdrawal and deletion actions.
- Attendance creation, correction and export.
- Model/configuration changes.

Do not log:
- Passwords, salts, session cookies, API secrets, encryption keys.
- Raw image bytes, embeddings or unnecessary personal identifiers.
- Complete request bodies.

## 9. Threat model summary

| Threat | Example | Mitigation / test |
|---|---|---|
| Account compromise | Guess/reuse password | scrypt, rate limit, generic errors |
| Privilege escalation | Teacher calls admin endpoint | backend RBAC negative test |
| IDOR | User accesses another student's record | ownership/resource-scope tests |
| Biometric theft | Database copied | AES-GCM; key stored separately |
| Replay/presentation attack | Printed photo or phone replay | two PAD strategies; report limitations |
| Unknown-person false accept | Stranger matched to enrolled person | open-set threshold and unknown test |
| Duplicate attendance | Retry or concurrent click | unique DB constraint + transaction |
| Malicious upload | Huge/malformed image | byte/dimension/frame limits |
| Secret leak | `.env` committed | `.gitignore`, pre-push scan |
| Data over-retention | Old images remain | retention schedule and deletion verification |

## 10. Security definition of done

A control is complete only when:
- It is implemented.
- An allowed-use test passes.
- A disallowed-use test fails safely.
- Sensitive information is not leaked in responses/logs.
- Reproduction steps are documented.
