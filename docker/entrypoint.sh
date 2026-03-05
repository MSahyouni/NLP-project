#!/usr/bin/env bash
set -euo pipefail

# =============================================================================
# Basir-OSINT API Entrypoint - Performance & Resource Optimization
# =============================================================================

# Calculate optimal worker count based on available resources
if [ -z "${WEB_CONCURRENCY:-}" ]; then
  CPU_COUNT=$(python - <<'PY'
import os

cpu_count = os.cpu_count() or 2
# Memory-aware worker calculation
# For 1 CPU: 2 workers
# For 2-4 CPUs: 2*CPU (4-8 workers)
# For 8+ CPUs: CPU (memory constraint)
if cpu_count <= 1:
    workers = 2
elif cpu_count <= 4:
    workers = min(8, cpu_count * 2)
else:
    workers = min(cpu_count, 12)  # Cap at 12 for memory efficiency

print(workers)
PY
)
  export WEB_CONCURRENCY="$CPU_COUNT"
fi

# Set Python memory optimization flags
export PYTHONUNBUFFERED=1
export PYTHONDONTWRITEBYTECODE=1
export PYTHONHASHSEED=random

# Log startup configuration
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "🚀 Basir-OSINT API Starting (Production Mode)"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "📊 Gunicorn Configuration:"
echo "   • Workers: ${WEB_CONCURRENCY}"
echo "   • Worker Class: ${WORKER_CLASS:-uvicorn.workers.UvicornWorker}"
echo "   • Timeout: ${GUNICORN_TIMEOUT:-120}s"
echo "   • Graceful Timeout: ${GUNICORN_GRACEFUL_TIMEOUT:-30}s"
echo "   • Max Requests per Worker: ${MAX_REQUESTS:-1000}"
echo "   • Max Requests Jitter: ${MAX_REQUESTS_JITTER:-50}"
echo "   • Keep-Alive: ${GUNICORN_KEEP_ALIVE:-5}s"
echo "   • API Port: ${API_PORT:-8000}"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

CMD_GUNICORN=(
  gunicorn
  -k "${WORKER_CLASS:-uvicorn.workers.UvicornWorker}"
  -w "${WEB_CONCURRENCY}"
  -b "0.0.0.0:${API_PORT:-8000}"
  --timeout "${GUNICORN_TIMEOUT:-120}"
  --graceful-timeout "${GUNICORN_GRACEFUL_TIMEOUT:-30}"
  --keep-alive "${GUNICORN_KEEP_ALIVE:-5}"
  --max-requests "${MAX_REQUESTS:-1000}"
  --max-requests-jitter "${MAX_REQUESTS_JITTER:-50}"
  --worker-tmp-dir /dev/shm  # Use shared memory for better performance
  --access-logfile "-"
  --error-logfile "-"
  --log-level info
  api.main:app
)

echo "✅ Gunicorn starting with ${WEB_CONCURRENCY} workers..."
exec "${CMD_GUNICORN[@]}"
