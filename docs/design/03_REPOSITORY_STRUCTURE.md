# 03 — Repository Structure and File Responsibilities

## 1. Proposed repository tree

Cursor should create this structure incrementally. It may adjust names slightly if it explains why. Do not create meaningless empty directories.

```text
automated-attendance-face-recognition/
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   ├── features/
│   │   │   ├── auth/
│   │   │   ├── students/
│   │   │   ├── courses/
│   │   │   ├── attendance/
│   │   │   └── camera/
│   │   ├── hooks/
│   │   ├── lib/
│   │   ├── styles/
│   │   ├── App.jsx
│   │   └── main.jsx
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── auth/
│   │   ├── students/
│   │   ├── courses/
│   │   ├── attendance/
│   │   ├── vision/
│   │   │   ├── detection/
│   │   │   ├── alignment/
│   │   │   ├── embeddings/
│   │   │   ├── matching/
│   │   │   └── liveness/
│   │   ├── security/
│   │   ├── db/
│   │   ├── audit/
│   │   ├── config.py
│   │   └── __init__.py
│   ├── tests/
│   ├── requirements.txt
│   └── run.py
├── models/
│   └── README.md
├── data/
│   ├── README.md
│   ├── manifests/
│   └── processed/
├── experiments/
│   ├── scripts/
│   ├── configs/
│   └── results/
├── scripts/
│   ├── setup/
│   ├── checks/
│   └── maintenance/
├── docs/
│   ├── design/
│   ├── decisions/
│   ├── dataset/
│   ├── evaluation/
│   └── report/
├── tests/
│   └── integration/
├── .env.example
├── .gitignore
├── README.md
├── THIRD_PARTY_NOTICES.md
└── LICENSE
```

## 2. What belongs where

| Path | Responsibility |
|---|---|
| `frontend/src/features/` | User-facing feature screens and components grouped by domain |
| `frontend/src/features/camera/` | Webcam permission, preview, bounded capture and upload; no recognition decisions |
| `frontend/src/lib/` | API client and shared frontend utilities |
| `backend/app/api/` | Flask blueprints/routes and request/response serialization |
| `backend/app/auth/` | Password hashing, login, sessions and role authorization |
| `backend/app/students/` | Student records and consent state |
| `backend/app/courses/` | Courses and class sessions |
| `backend/app/attendance/` | Attendance decisions, review, corrections, exports and duplicate rules |
| `backend/app/vision/` | OpenCV detector, embedding, matching and liveness pipeline |
| `backend/app/security/` | AES-GCM, key loading, validation and safe error handling |
| `backend/app/db/` | SQLite connection, schema and repositories |
| `backend/app/audit/` | Sensitive action audit events |
| `models/` | Model setup instructions only; actual model binaries are not committed |
| `data/` | Manifests and approved derived data; raw biometric data stays local and ignored |
| `experiments/` | Reproducible evaluation scripts/configurations/results |
| `scripts/` | Setup, integrity checks, model download and maintenance scripts |
| `docs/design/` | Architecture, requirements, privacy and evaluation design |
| `docs/decisions/` | Architecture Decision Records (ADRs) |
| `docs/report/` | Final assignment report and demo notes |

## 3. Files to create in Milestone 0

- `.gitignore`
- `.env.example` (only variable names and safe example placeholders)
- `README.md`
- `frontend/package.json`
- `frontend/vite.config.js`
- `frontend/src/main.jsx`
- `frontend/src/App.jsx`
- `backend/requirements.txt`
- `backend/run.py`
- `backend/app/__init__.py`
- `backend/app/api/health.py` or equivalent health blueprint
- `backend/tests/test_health.py`
- `docs/design/` copies of approved design documents
- `THIRD_PARTY_NOTICES.md` with a verification checklist (not unverified license claims)

## 4. Naming and code organization rules

- Python package/module names use lowercase snake_case.
- React components use PascalCase; hooks start with `use`.
- Keep HTTP route functions thin.
- Keep database access out of React.
- Keep all attendance decisions on the backend.
- Do not create a `services/` microservice directory.
- Do not commit runtime database files, model weights, raw images, exported attendance, secrets or virtual environments.

## 5. Git hygiene

Suggested `.gitignore` entries:

```gitignore
# Python
.venv/
venv/
__pycache__/
*.py[cod]
.pytest_cache/
.mypy_cache/
.ruff_cache/

# Node
node_modules/
frontend/dist/

# Secrets and local config
.env
.env.*
!.env.example
*.pem
*.key

# Runtime data and databases
*.db
*.sqlite
*.sqlite3
instance/
uploads/
exports/

# Models and biometric data
models/*.onnx
models/*.bin
data/raw/
data/consented/
data/private/
data/embeddings/
*.npy

# Logs and temporary files
*.log
*.tmp
.DS_Store
Thumbs.db
```

Review ignore rules before first push. If a secret or biometric file was committed, adding it to `.gitignore` later does not remove it from Git history; rotate exposed secrets and clean history carefully.
