# Setup Guide

## Requirements

- Python 3.10+
- Windows PowerShell (for local scripts)

## Python environment policy

- Always run inside `.venv`.
- Do not install packages with global `pip`.
- Use `.venv\Scripts\python` on Windows (or `.venv/bin/python` on Linux/macOS).

## Project structure

- API: `apps/api`
- Root scripts: `scripts/start_local.ps1`, `scripts/stop_local.ps1`

## First run

1. Open terminal in project root.
2. Run:

```powershell
./scripts/start_local.ps1
```

The script bootstraps virtualenv/dependencies and starts API only.

Manual alternative (also venv-only):

```powershell
if (!(Test-Path .venv)) { python -m venv .venv }
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install -r apps/api/requirements.txt
.\.venv\Scripts\python -m uvicorn app.main:app --app-dir apps/api --host 127.0.0.1 --port 8000
```

## Verify

- API health: `http://127.0.0.1:8000/health`
- Swagger docs: `http://127.0.0.1:8000/docs`

## Stop

```powershell
./scripts/stop_local.ps1
```
