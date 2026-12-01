# 02 — System Architecture

## 1. Architecture decision

**Selected baseline:** React + Vite frontend, one Flask backend, one SQLite database and an OpenCV-based computer-vision module, all running locally on one laptop.

This is intentionally a small modular monolith. The application has clear Python modules, but they are not separate deployable services.

### Why this architecture

- React is confirmed by the developer and provides browser webcam access.
- Flask is lightweight and sufficient for a local REST API.
- SQLite avoids maintaining a database server and supports this assignment's single-host workload.
- One backend avoids service-to-service networking, distributed authentication and cross-service failure modes.
- CPU-oriented OpenCV YuNet/SFace avoids requiring a GPU or a large training framework.
- No Docker/Nginx/microservices: these were optional additions in the previous design and repeatedly encountered package/build friction on this laptop.

## 2. Context diagram

```mermaid
flowchart TD
    U[Admin / Teacher] --> B[Browser]
    C[Browser camera permission] --> B
    B -->|HTTP localhost| API[Flask API]
    API --> AUTH[Authentication and authorization]
    API --> DOMAIN[Attendance and academic logic]
    API --> CV[Computer vision pipeline]
    DOMAIN --> DB[(SQLite)]
    CV --> MODELS[YuNet and SFace ONNX models]
    CV --> ENC[Embedding encryption]
    ENC --> DB
```

## 3. Runtime flow

1. User opens the local React application in a browser.
2. User signs in. Flask validates credentials and establishes an authenticated session.
3. Browser requests camera access using `navigator.mediaDevices.getUserMedia()`.
4. React displays a local preview. Capture size, frame rate and number of frames are bounded.
5. React captures a frame (or short sequence) using a video element and canvas.
6. React sends the image/frame sequence to a protected Flask endpoint.
7. Flask validates payload size, dimensions, type and session/course context.
8. Vision module detects faces, checks image quality, aligns faces and extracts embeddings.
9. Recognition compares embeddings with enrolled encrypted templates after authorized decryption.
10. Liveness policy evaluates required evidence. A still image cannot provide temporal challenge-response proof.
11. Flask applies server-side policy: known + acceptable quality + PAD pass + valid session + no duplicate.
12. Eligible attendance is inserted transactionally. Uncertain/unknown/failed cases are not marked and are sent to review or rejected with a safe reason.
13. React renders the server response; it does not calculate or override identity/attendance.

## 4. Frontend/backend integration

### Development

- Vite dev server serves React.
- Vite proxy forwards `/api/*` to Flask on a local loopback address.
- Prefer same-origin proxy behavior to avoid broad CORS.
- Flask should bind to `127.0.0.1` during local development unless a deliberate LAN demo is approved.

### Submission/demo

Choose one reproducible local mode:
- Build React (`npm run build`) and let Flask serve the generated static assets; or
- Start Flask and Vite as two documented local processes.

Do not require an external cloud host. Camera APIs are available in secure contexts; `localhost` is treated as a trustworthy local origin by modern browsers.

## 5. Backend module boundaries

- `api/`: route definitions and HTTP parsing only.
- `auth/`: password verification, sessions, role checks.
- `students/`: student and consent workflows.
- `courses/`: courses and class sessions.
- `attendance/`: policy, duplicate prevention, review and correction.
- `vision/`: detection, alignment, embeddings, matching and liveness orchestration.
- `security/`: encryption/key loading, validation and safe error helpers.
- `db/`: connection management, schema initialization/migrations and repositories.
- `audit/`: append-only event creation and safe event serialization.

Do not put all logic in Flask route functions. Routes call service functions; services own business rules; repositories own database access.

## 6. Data ownership

The single application owns one SQLite database. No second database or service boundary is needed. Use foreign keys and transaction boundaries. Biometric templates are encrypted before persistence. Do not store raw frames in SQLite.

## 7. Failure behavior

| Failure | Required behavior |
|---|---|
| Camera denied/unavailable | Explain camera is unavailable; no attendance |
| No face | Ask for a new capture; no attendance |
| Multiple/ambiguous detections | Process each face independently; uncertain ones go to review |
| Model missing/hash mismatch | Disable recognition and show safe setup error; no attendance |
| Database unavailable/corrupt | Stop writes; do not report success |
| Recognition timeout | Return retryable failure; no attendance |
| Liveness fail/uncertain | Reject automatic mark; manual review if appropriate |
| Unknown identity | Keep unknown; never force nearest identity |
| Duplicate request | Return existing/duplicate outcome; do not create second row |
| Encryption key missing | Fail closed; do not write plaintext template |

## 8. Performance boundaries

- Resize frames to a documented maximum before inference.
- Bound upload bytes, pixel dimensions, frame count and inference duration.
- Avoid unbounded queues or parallel inference.
- Benchmark detection, embedding, matching and full request separately.
- Record machine specs and exact software/model versions.

## 9. Security boundary

The browser is untrusted. Every protected action is validated by Flask. Localhost-only binding reduces network exposure but is not a substitute for authentication, authorization, input validation or encryption.

## 10. Architecture decisions explicitly retired

- Nginx reverse proxy.
- Docker and Docker Compose.
- Streamlit.
- Two FastAPI microservices.
- Two PostgreSQL containers and split database ownership.
- Inter-service credentials, JWT between services and private service networks.
- Kubernetes, Redis, Kafka, service mesh and cloud object storage.

Reconsider any retired component only if a documented requirement or measured limitation justifies it.
