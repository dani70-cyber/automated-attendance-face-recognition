# 08 — GitHub and Development Workflow

## 1. New repository

Suggested repository name:

`automated-attendance-face-recognition`

Create a new repository under the developer's GitHub account. Choose public/private according to course rules. If the repository is public, never include real participant images, student data, consent forms, database files, encryption keys or private exports.

Do not delete the previous repository until any useful code, model files, scripts, model hashes and evidence have been backed up and reviewed. Reuse verified assets selectively; do not copy the retired architecture.

## 2. Local tools

- Git for version control.
- Cursor IDE Agent for assisted implementation.
- Node.js LTS + npm for React/Vite.
- Python 3.12 project virtual environment (confirm compatibility before pinning).
- OpenCV headless package for server-side CV (avoid GUI extras unless actually required).
- SQLite (Python standard library).
- Browser with webcam and localhost support.

Keep Node and Python installation steps separate. Do not run large dependency installations in parallel on the unstable laptop.

## 3. Initial Git commands

Run from the new project root after confirming it is empty:

```powershell
git init
git branch -M main
git status
```

After Milestone 0 is reviewed:

```powershell
git add .
git status
git diff --cached
git commit -m "chore: initialize project skeleton"
```

Create the GitHub repository through GitHub UI or CLI only when the developer chooses. Then connect the exact remote URL:

```powershell
git remote add origin <YOUR_GITHUB_REPOSITORY_URL>
git remote -v
git push -u origin main
```

Never invent the remote URL. Do not force-push. Review staged files before every push.

## 4. Branch workflow

Suggested branches:
- `main`: known working baseline.
- `feat/project-skeleton`
- `feat/auth-and-data`
- `feat/recognition`
- `feat/liveness`
- `feat/frontend`
- `feat/evaluation`

For a solo project, branches are optional but useful checkpoints. Use small commits with descriptive messages.

## 5. Python environment

Example PowerShell workflow:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip --version
python -m pip install --upgrade pip
pip install -r backend\requirements.txt
```

If activation is blocked, invoke the venv interpreter directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

Do not assume system Python has project dependencies. Pin versions only after testing the actual environment.

## 6. Frontend environment

From `frontend/`:

```powershell
npm install
npm run dev
```

Production build check:

```powershell
npm run build
```

Do not commit `node_modules/` or `dist/`.

## 7. Development run

The exact scripts are established in Milestone 0. Initial expected approach:

Terminal 1 — backend:
```powershell
.\.venv\Scripts\python.exe backend\run.py
```

Terminal 2 — frontend:
```powershell
cd frontend
npm run dev
```

Open the localhost URL printed by Vite. Confirm the UI can reach Flask `/api/health` through the Vite proxy.

## 8. Pre-push checklist

- [ ] `.env` and local secret files are ignored.
- [ ] SQLite DB and backups are ignored.
- [ ] Model weights and downloaded wheels are ignored.
- [ ] Raw images, biometric embeddings and consent records are ignored.
- [ ] No student names/numbers or real attendance exports.
- [ ] No password, cookie, token or encryption key in source/history.
- [ ] No unlicensed images/icons/components copied into frontend.
- [ ] `git status` and staged diff reviewed.
- [ ] Tests/build commands actually run and results recorded.

## 9. Hardware-aware installation

The previous laptop showed intermittent ZIP CRC/zlib errors while reading package wheels. The exact failing component has not been conclusively diagnosed; RAM is suspected but not proven.

- Avoid repeated large downloads.
- Use one install at a time.
- Verify downloaded model hashes.
- Keep a copy of already verified model files outside the repository.
- Run integrity/self-check scripts before major experiments.
- Do not commit wheels or model weights to GitHub.
- Record actual installation failures and recovery; do not hide them.
