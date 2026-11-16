#!/usr/bin/env bash
# Check the local demo prerequisites and print the exact next step for anything missing.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ok=0
warn=0

say() { printf '%s\n' "$*"; }
good() { printf '  ok    %s\n' "$*"; }
bad() { printf '  MISS  %s\n' "$*"; ok=1; }
note() { printf '  note  %s\n' "$*"; warn=1; }

say "Forge Voice doctor"
say "------------------"

if [[ "$(uname -s)" == "Linux" ]]; then
  good "Linux host"
else
  bad "Linux is required for the host-networking demo; this is $(uname -s)"
fi

if command -v python3.12 >/dev/null 2>&1; then
  good "python3.12 ($(python3.12 --version 2>&1))"
else
  bad "python3.12 is missing; install Python 3.12+ and run make install"
fi

if command -v curl >/dev/null 2>&1; then
  good "curl"
else
  bad "curl is missing; install curl for the health checks"
fi

if [[ -x "$ROOT/.tools/livekit-server" ]]; then
  good "pinned livekit-server in .tools/"
else
  note "livekit-server is missing; run make bootstrap (one network download)"
fi

if command -v docker >/dev/null 2>&1; then
  if docker info >/dev/null 2>&1; then
    good "Docker daemon reachable (Compose path available)"
  else
    note "Docker is installed but the daemon is not reachable; the host-binary demo still works"
  fi
else
  note "Docker is not installed; the host-binary demo (make demo-local) still works"
fi

if command -v lfm3 >/dev/null 2>&1; then
  if curl -fsS --max-time 3 http://127.0.0.1:8082/health >/dev/null 2>&1; then
    good "LFM3-Audio-2B is healthy on 127.0.0.1:8082"
  else
    bad "LFM3-Audio-2B is not answering; start it with: lfm3 audio"
  fi
else
  bad "the lfm3 command is missing; install the local model runtime first"
fi

if command -v nvidia-smi >/dev/null 2>&1; then
  note "GPU: $(nvidia-smi --query-gpu=name,memory.total,memory.used --format=csv,noheader 2>/dev/null | head -1)"
else
  note "nvidia-smi is not available; the demo expects a local GPU with the model loaded"
fi

if command -v ss >/dev/null 2>&1; then
  for port in 7880 8000 8081; do
    if ss -ltn 2>/dev/null | awk '{print $4}' | grep -q ":${port}$"; then
      note "port ${port} is already listening; stop the old demo with make down or free the port"
    else
      good "port ${port} is free"
    fi
  done
fi

say ""
if [[ "$ok" -ne 0 ]]; then
  say "Some required pieces are missing. Fix the MISS lines, then run make demo."
  exit 1
fi
say "Ready. Start the model with 'lfm3 audio' if it is not running, then run 'make demo'."
if [[ "$warn" -ne 0 ]]; then
  say "The notes above are optional for the host-binary path."
fi
