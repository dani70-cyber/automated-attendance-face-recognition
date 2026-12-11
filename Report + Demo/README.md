# Automated Attendance via Face Recognition

Bahria University Lahore, BSCS 5, AI CCP Assignment 4 (individual project).
Local classroom prototype: React + Vite frontend, Flask backend, SQLite, OpenCV YuNet/SFace.
Not production-ready and not spoof-proof.

## Features
Admin/teacher login, consent-gated face enrolment, encrypted templates, head-turn and texture
liveness checks, attendance marking, CSV export.
Not implemented: review page, record correction, delete-on-request screen.

## Setup (Windows PowerShell)
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
cd frontend; npm install
```
Download the YuNet and SFace models into `models\` (see `models\README.md`).
Create `.env` from `.env.example`. The app does not load `.env` by itself, so load it into the shell.

## Run (two terminals)
```powershell
cd backend; ..\.venv\Scripts\python.exe run.py
cd frontend; npm run dev
```
Open http://localhost:5173.

## Tests
```powershell
cd backend; ..\.venv\Scripts\python.exe -m pytest
```
Known issue: login/password tests failed intermittently on the development laptop.

Face images, databases, secrets and model files are never committed.
