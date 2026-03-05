# SQLite Setup Guide

## Default local database

The API uses local SQLite for development unless overridden by `.env`.

## Start with SQLite

```powershell
./scripts/start_local.ps1
```

## Database files

Typical files at project root/data may include:
- `basir.db`
- `data/basir_osint.db` (depending on configuration)

## Reset (optional)

1. Stop services:

```powershell
./scripts/stop_local.ps1
```

2. Remove the SQLite file you are using.
3. Start again with `./scripts/start_local.ps1`.
