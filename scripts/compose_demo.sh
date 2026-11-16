#!/usr/bin/env bash
# Start the local Docker Compose stack.
# LFM3-Audio-2B stays on the host GPU; the agent reaches host.docker.internal:8082.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ $# -gt 0 && "$1" != "local" ]]; then
  echo "usage: $0 [local]" >&2
  exit 2
fi
# shellcheck source=scripts/python_bin.sh
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/python_bin.sh"
PYTHON_BIN="$(find_python_bin)" || exit 1
die() {
  echo "$*" >&2
  exit 1
}

"$ROOT/scripts/prepare_local_env.sh" "$ROOT"

if [[ -f "$ROOT/.env.local" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "$ROOT/.env.local"
  set +a
fi
command -v curl >/dev/null 2>&1 || die \
  "curl is required for the local LFM3 /health preflight and health checks."
command -v docker >/dev/null 2>&1 || die \
  "Docker is not installed. Use 'make demo-local' for the host-binary demo, or install Docker Compose."
docker compose version >/dev/null 2>&1 || die \
  "Docker Compose v2 is not available. Use 'make demo-local', or install Docker Compose."
docker info >/dev/null 2>&1 || die \
  "The Docker daemon is not reachable. Start Docker, or use 'make demo-local' for the host-binary demo."

[[ -n "${LIVEKIT_API_SECRET:-}" ]] || die \
  "LIVEKIT_API_SECRET is empty. Run scripts/prepare_local_env.sh or set it in .env.local."

case "${LIVEKIT_URL:-ws://localhost:7880}" in
  ws://localhost:7880|ws://127.0.0.1:7880) ;;
  *) die "Local-only stack: LIVEKIT_URL must be ws://localhost:7880, not ${LIVEKIT_URL}." ;;
esac

# LFM3 is a host service. Map the container name back to loopback for this check.
LFM3_BASE="${LFM3_AUDIO_BASE_URL:-http://127.0.0.1:8082}"
LFM3_HOST_CHECK="${LFM3_BASE/host.docker.internal/127.0.0.1}"
LFM3_HOST_CHECK="${LFM3_HOST_CHECK%/}"
if ! curl -fsS --max-time 3 "$LFM3_HOST_CHECK/health" >/dev/null 2>&1; then
  die "LFM3-Audio-2B is not healthy at $LFM3_HOST_CHECK/health. Start it with 'lfm3 audio' and wait for /health."
fi

# Fail closed before Compose if a local port is already taken (often a stale stack).
"$PYTHON_BIN" - <<'PY'
import socket
import sys

for port, kind in (
    (7880, socket.SOCK_STREAM),
    (7881, socket.SOCK_STREAM),
    (7882, socket.SOCK_DGRAM),
    (8000, socket.SOCK_STREAM),
    (8081, socket.SOCK_STREAM),
):
    sock = socket.socket(socket.AF_INET, kind)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind(("127.0.0.1", port))
    except OSError:
        print(
            f"Port {port} is already in use. Stop the old stack with 'make down' "
            "or free the port before `make demo`.",
            file=sys.stderr,
        )
        sys.exit(1)
    finally:
        sock.close()
PY

cd "$ROOT"
mkdir -p data recordings
echo "MODE: Docker Compose stack (Linux host networking; one local model)."
echo "Starting the local Compose stack …"
if ! docker compose up -d --build --wait --wait-timeout 300; then
  echo
  echo "The stack did not become healthy. Diagnostics:" >&2
  docker compose ps >&2 || true
  docker compose logs --tail=80 livekit web agent >&2 || true
  echo "Check LFM3 with 'lfm3 audio' and curl http://127.0.0.1:8082/health; see docs/runbook.md." >&2
  exit 1
fi

cat <<EOF

Forge Voice is running on localhost:
  Browser demo  http://localhost:8000
  Dashboard     http://localhost:8000/dashboard
  Admin         http://localhost:8000/admin
  LiveKit       ws://localhost:7880

Model:   LFM3-Audio-2B (STT + conversation + TTS, local only)
Logs:    make logs
Stop:    make down
Reset:   make reset   (synthetic data only; reseeds)
Health:  make health
EOF
