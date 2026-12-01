# 01 — Project Overview and Requirements

## 1. Project identity

| Field | Value |
|---|---|
| Project | Automated Attendance via Face Recognition |
| Course | CCP Assignment 4 |
| Institution | Bahria University Lahore |
| Program/semester | BSCS 5 — AI |
| Developer | Solo; instructor-approved |
| Deadline | 12 December 2026 |
| Runtime target | Local laptop, CPU-first |
| Client | React browser application |
| Server | One Flask application |
| Database | SQLite |

## 2. Problem statement

Manual attendance consumes class time and can be inaccurate. This project investigates a local attendance-support system that detects multiple faces in classroom captures, compares detected faces with consented enrolled identities, applies liveness checks, rejects unknown or uncertain identities and records attendance against a specific course session.

The system is decision support, not an unquestionable authority. A model match is not proof of identity. Uncertain results must be reviewable and correctable by an authorized human.

## 3. Scope

### In scope — mandatory

- Admin login.
- Student records and consent status.
- Course and class-session management.
- Face enrollment and quality checks.
- Multi-face detection.
- Embedding-based face recognition.
- Unknown-person rejection.
- Two liveness strategies, tested and compared.
- Attendance records with timestamp and session association.
- Duplicate prevention.
- Review of uncertain/low-confidence cases.
- Authorized correction with reason and audit history.
- CSV export.
- Biometric withdrawal/deletion workflow.
- Retention policy and access/audit logs.
- Dataset documentation, evaluation scripts, report and demonstration.

### Out of scope for the baseline

- Cloud hosting or cloud inference.
- Mobile applications.
- Multi-tenant SaaS.
- Payment systems.
- Microservices, Docker, Kubernetes, Redis, Kafka or message brokers.
- Training a large deep-learning model from scratch.
- Automatic attendance based on a single still image when liveness evidence is insufficient.
- Production deployment in a high-stakes institutional environment.

## 4. User roles

| Role | Permissions |
|---|---|
| Administrator | Manage staff accounts, students, courses, sessions, enrollment status, attendance review/correction, export, deletion requests and audit view |
| Teacher/operator | View assigned sessions and attendance, review uncertain cases, submit correction requests or correct within granted scope |
| Student/participant | No admin dashboard access; provides consent and may request withdrawal/deletion through the documented process |

For a minimum viable implementation, Admin and Teacher can be enforced as backend roles. Do not rely on hiding UI buttons.

## 5. Functional requirements and acceptance checks

| ID | Requirement | Acceptance evidence |
|---|---|---|
| FR-01 | Admin authentication | Valid login succeeds; invalid login is rejected generically |
| FR-02 | Role authorization | Unauthorized role receives 403 for restricted operation |
| FR-03 | Student management | Create/read/update/deactivate validated records |
| FR-04 | Consent | Enrollment blocked without recorded consent status and timestamp |
| FR-05 | Enrollment | Multiple permitted captures quality-checked; template associated with opaque student ID |
| FR-06 | Multi-face detection | One frame can return zero, one or multiple face boxes |
| FR-07 | Recognition | Candidate identity and similarity/decision metadata returned |
| FR-08 | Unknown rejection | Unenrolled person is rejected under calibrated open-set threshold |
| FR-09 | Uncertainty | Low-quality, ambiguous or borderline result goes to manual review |
| FR-10 | Liveness | Automatic attendance requires configured PAD policy to pass |
| FR-11 | Two PAD strategies | At least two approaches implemented/evaluated with comparable protocol |
| FR-12 | Attendance | Eligible result recorded against student, course session and timestamp |
| FR-13 | Duplicate prevention | Repeated/concurrent submission cannot create duplicate student-session attendance |
| FR-14 | Review | Authorized operator can inspect uncertain cases |
| FR-15 | Correction | Old/new status, actor, timestamp and reason are auditable |
| FR-16 | CSV export | Authorized user exports filtered data; spreadsheet formula injection mitigated |
| FR-17 | Deletion | Biometric deletion is executed and verified; related academic records follow retention policy |
| FR-18 | Audit | Sensitive administrative actions recorded without secrets or biometric payloads |

## 6. Non-functional requirements

- CPU operation; no mandatory GPU.
- Aim for approximately 1–2 seconds per person if hardware and capture conditions permit; report measured median and tail latency, never promise in advance.
- Graceful failure when camera, model, database or recognition is unavailable.
- Minimal dependencies and small local footprint.
- Reproducible installation and experiments.
- Privacy-by-design and least privilege.
- Clear README and a demo reproducible on another compatible machine.

## 7. Rubric mapping

| Rubric area | Weight | Evidence to produce |
|---|---:|---|
| Problem, stakeholders, threat model | 15 | Problem analysis, stakeholder table, threat model |
| Data collection and ethics | 10 | Consent, dataset manifest, license/source notes |
| Design justification and AI techniques | 20 | Architecture, detector/embedding/PAD rationale |
| Implementation | 15 | Working end-to-end app and tests |
| Evaluation | 20 | Recognition/PAD metrics, robustness, latency, ablation |
| Critical discussion | 10 | Error analysis, limitations, privacy/fairness caveats |
| Report/demo/contribution | 10 | 12–18 page report, <=10 min demo, individual statement |

## 8. Definition of done

A requirement is complete only when:
1. The code path exists.
2. A positive test demonstrates intended behavior.
3. A negative or failure-path test demonstrates safe rejection where applicable.
4. The README explains how to reproduce it.
5. Evidence is recorded from an actual run.

A planned feature, screenshot of a mockup or passing syntax check does not prove a full workflow works.
