# 09 — Milestone Roadmap (30 November–12 December 2026)

**Deadline:** 12 December 2026. This is an aggressive 12-day plan. Protect the mandatory end-to-end workflow and evidence first; polish is secondary.

## Milestone 0 — Repository and environment (30 Nov)

Deliver:
- New GitHub repository and clean local root.
- React + Vite frontend.
- Flask backend.
- `/api/health` endpoint and frontend API status indicator.
- `.gitignore`, `.env.example`, README and test command.
- Python and Node setup instructions.
- No recognition or full database logic yet.

Acceptance:
- Frontend starts.
- Flask starts.
- React can call Flask health endpoint.
- Frontend production build passes.
- Backend health test passes.
- No secret/runtime/model/data files staged.

## Milestone 1 — Verify hardware, dependencies and models (30 Nov–1 Dec)

Deliver:
- Python environment.
- OpenCV import/version test.
- `selfcheck.py` with a real ZIP integrity check and deterministic numerical check.
- Model downloader/verifier with official SHA-256 values.
- YuNet/SFace sample inference check.
- Record actual hardware and failures.

Do not download models on every application start.

## Milestone 2 — Consent, dataset and baseline (1–2 Dec)

Deliver:
- Consent form draft and withdrawal process.
- Public benchmark selected with license/protocol recorded.
- Pseudonymous manifest schema.
- Collection plan and actual-count tracker.
- Baseline detection/embedding demo on permitted images.

Start data collection early; dataset availability is a major risk.

## Milestone 3 — Database and admin foundation (2–4 Dec)

Deliver:
- SQLite schema and foreign keys.
- Admin setup/login with scrypt.
- Role checks and negative tests.
- Students, consent, courses and class sessions.
- Basic React admin screens.

## Milestone 4 — Enrollment and recognition (4–6 Dec)

Deliver:
- Consent-gated enrollment.
- Face quality checks and embedding extraction.
- AES-GCM encryption/decryption tests.
- Similarity scoring and validation threshold selection.
- Unknown and uncertain rejection.
- Multi-face handling.
- Duplicate prevention.

## Milestone 5 — Liveness (6–8 Dec)

Deliver:
- Texture/frequency PAD candidate.
- Multi-frame temporal/motion PAD candidate.
- Print, phone and replay test protocol.
- Per-attack APCER/BPCER.
- Fail-closed integration.
- Honest limitations.

## Milestone 6 — Attendance workflow and React UI (8–9 Dec)

Deliver:
- Browser webcam capture and permission handling.
- Session selection and attendance capture.
- Review queue.
- Manual correction with reason/audit.
- CSV export with safe output handling.
- Deletion/withdrawal workflow.

## Milestone 7 — Evaluation and hardening (9–10 Dec)

Deliver:
- FAR/FRR/EER and ROC/DET.
- Precision/recall/F1 and open-set metrics.
- PAD metrics by attack type.
- Robustness checks.
- Latency/resource benchmarks.
- At least one ablation.
- Error analysis and repeatability check.
- Security positive/negative tests.

## Milestone 8 — Report and demo (11–12 Dec)

Deliver:
- 12–18 page report.
- README with exact reproduction steps.
- Dataset description and consent template.
- Model/dataset citations and third-party notices.
- Architecture diagram.
- Demo <=10 minutes, including a live spoofing attempt.
- Individual contribution statement.
- Final GitHub review and submission package.

## Priority if time becomes critical

P0:
1. Working local app.
2. Consent and privacy controls.
3. Detection/recognition with unknown rejection.
4. Two PAD approaches and honest evaluation.
5. Attendance duplicate prevention.
6. Admin review/correction/export/deletion.
7. Report/demo.

P1:
- Visual polish.
- Extra filters and dashboard charts.
- Optional advanced liveness challenge.
- Additional robustness experiments beyond the minimum.

Do not sacrifice test evidence and report accuracy for UI animation or optional features.
