# Automated Attendance via Face Recognition

Bahria University Lahore, BSCS 5, AI CCP Assignment 4 (individual project).
Local-only classroom prototype: React + Vite frontend, one Flask backend, SQLite,
OpenCV YuNet/SFace. Not production-ready and not spoof-proof.

**Status:** Milestone 0 (skeleton + health check). No recognition, database or
authentication yet.

## Setup
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
cd frontend
npm install
```

## Run (two terminals)
```powershell
# Terminal 1: backend (127.0.0.1:5000)
.\.venv\Scripts\python.exe backend\run.py

# Terminal 2: frontend (Vite proxies /api to Flask)
cd frontend
npm run dev
```

## Checks
```powershell
cd backend; ..\.venv\Scripts\python.exe -m pytest
cd frontend; npm run build
```

## Notes
- Flask prints a "development server" warning; this is expected for local use.
- Model files, `.env`, databases and biometric data are never committed.
- Design docs: `docs/design/`.