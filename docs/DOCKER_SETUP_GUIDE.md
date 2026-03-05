# Docker Setup Guide

## Status

This workspace is optimized for local script-based startup.

If you need containers, use the root `docker-compose.yml` as your baseline and adapt image/runtime settings to your environment.

## Minimal check

```powershell
docker compose config
```

## Recommendation

For day-to-day development, prefer:

```powershell
./scripts/start_local.ps1
```
