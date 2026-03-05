# Setup Guide

## Requirements

- Python 3.10+
- Node.js 18+
- Windows PowerShell (for local scripts)

## Current web versions

Current values in `apps/web/package.json`:

- `next`: `^15.5.10`
- `react`: `^18.3.1`
- `react-dom`: `^18.3.1`
- `typescript`: `^5.0.0`
- `eslint`: `^8.57.1`
- `eslint-config-next`: `^15.5.10`

## Project structure

- API: `apps/api`
- Web: `apps/web`
- Root scripts: `scripts/start_local.ps1`, `scripts/stop_local.ps1`

## First run

1. Open terminal in project root.
2. Run:

```powershell
./scripts/start_local.ps1
```

The script bootstraps virtualenv/dependencies and starts API + Web.

## Daily web commands

```powershell
cd apps/web
npm run lint
npm run lint:fix
npm run type-check
npm run build
```

## Verify

- API health: `http://127.0.0.1:8000/health`
- Swagger docs: `http://127.0.0.1:8000/docs`
- Web UI: `http://127.0.0.1:3000`

## Stop

```powershell
./scripts/stop_local.ps1
```
