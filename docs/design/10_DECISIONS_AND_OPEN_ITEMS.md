# 10 — Architecture Decisions and Open Items

## 1. Confirmed decisions

| ID | Decision | Status / rationale |
|---|---|---|
| D-01 | Retire Docker, Nginx, two FastAPI services and two PostgreSQL containers | Confirmed; not required by assignment and previous build/install issues |
| D-02 | One laptop and free tools; CPU-first | Confirmed |
| D-03 | Restart design from clean repository and implement incrementally | Confirmed |
| D-04 | React browser UI with direct browser webcam access | Confirmed by developer in this restart |
| D-05 | One Flask backend | Adopted as lean API choice; verify during Milestone 0 |
| D-06 | SQLite | Adopted as lean local database choice |
| D-07 | YuNet + SFace candidate embedding pipeline | Previously downloaded; verify files/hashes and license |
| D-08 | Password hashing with scrypt | Lean standard-library baseline |
| D-09 | AES-256-GCM for biometric templates | Security baseline |
| D-10 | Two PAD approaches: texture/frequency and temporal/motion | Required experimental comparison |
| D-11 | Unknown/uncertain/PAD-failed cases never auto-mark attendance | Safety/business rule |
| D-12 | New GitHub repo and fresh project structure | Requested restart |

## 2. Explicitly superseded decisions

- Tkinter as the primary UI: superseded by React after explicit user confirmation.
- Streamlit: retired.
- Flask as fallback only: Flask is now the selected backend.
- Docker/Compose/Nginx/microservices/PostgreSQL: retired.
- Old service-to-service authentication/networking: not applicable to the single-backend design.

## 3. Hardware risk record

The prior progress document records repeated ZIP CRC/zlib read failures on the laptop, including multiple reads of identical wheel bytes. SHA-256 reads of the wheel were consistent. This suggests a machine-level memory/CPU/storage issue; RAM was the leading suspicion but is **not proven**.

Known machine details from the recorded tests:
- Intel Core i7-4980HQ @ 2.80 GHz.
- Two 4 GB RAM sticks (8 GB total reported).
- Windows 10 build 19045.
- Project virtual environment Python 3.12.7; system Python 3.14.6.
- OpenCV headless 4.10.0.84 and NumPy 2.5.5 were previously installed successfully after retries.
- YuNet and SFace files were previously downloaded and hash-verified, but recheck before reuse.

Do not claim RAM has been diagnosed or repaired. Preserve integrity checks and record future test evidence.

## 4. Open items to verify before implementation

| ID | Question / task | Required action |
|---|---|---|
| O-01 | Does the current new workspace contain any files? | Inspect before writing/overwriting |
| O-02 | Is the previous model directory backed up? | Locate files and verify SHA-256 |
| O-03 | Does strengthened `selfcheck.py` pass? | Run and record full output |
| O-04 | Does `demo_match.py` work on same/different permitted photos? | Run and record output |
| O-05 | Does webcam work in target browser on localhost? | Test camera permission and capture early |
| O-06 | Which public benchmark is selected? | Verify license and official protocol |
| O-07 | Consent wording approved? | Confirm institutional/participant process |
| O-08 | Actual dataset counts? | Track actual counts only |
| O-09 | Exact retention duration? | Set based on course/institution approval; do not invent |
| O-10 | Session approach? | Choose server-side cookie session or scoped token and test |
| O-11 | Exact package versions? | Pin only after successful local tests |
| O-12 | Final UI component library? | Prefer small, accessible dependencies; license-check any copied code/assets |

## 5. Architecture Decision Record template

Create one file per meaningful change under `docs/decisions/`, e.g. `ADR-001-react-flask-sqlite.md`.

```markdown
# ADR-NNN: Short decision title

- Status: Proposed / Accepted / Superseded
- Date:
- Context:
- Decision:
- Alternatives considered:
- Consequences:
- Evidence/tests:
- Follow-up:
```

## 6. Change control

If a new requirement forces a change:
1. Explain why the current design cannot meet it.
2. Compare the smallest viable alternatives.
3. Record the decision in an ADR.
4. Update architecture, repository tree, security and roadmap documents.
5. Only then change implementation.

Do not silently reintroduce complexity.
