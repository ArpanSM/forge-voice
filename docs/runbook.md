# Local runbook

**What this is:** the one-page start, stop, reset and recovery guide for the local Forge Voice demo.
**For:** the person running the demo on the Linux GPU laptop.
**Status:** local-only; not a production operations manual.

## What runs

| Piece | Where |
|---|---|
| Browser demo, dashboard, review and admin | `http://127.0.0.1:8000` |
| Self-hosted LiveKit signal and WebRTC | `ws://localhost:7880`, TCP 7881, UDP 7882 |
| LFM3-Audio-2B (STT + conversation + TTS) | `http://127.0.0.1:8082` |
| LiveKit agent worker | health on `127.0.0.1:8081` |
| Call records and traces | `./data` |

Everything binds to loopback. The Compose path uses Linux host networking so the browser and the agent share LiveKit's loopback media. There is no hosted URL, Cloud transport, SIP trunk or paid provider in this path.

## Before the first run

- Linux laptop with a GPU that can hold the local model (the demo was measured on a 4 GB GTX 1050 Ti).
- Python 3.12+.
- `curl`.
- Docker Compose v2.20+ for the Compose path, or the host-binary fallback.
- `lfm3` on `PATH` (the local model loader).
- Free ports: 7880, 7881, 7882, 8000, 8081, 8082.

```bash
make install
make bootstrap
cp .env.example .env.local
scripts/prepare_local_env.sh .
make doctor
```

`make doctor` prints a MISS for anything required and a note for anything optional. It never changes the system.

## Start

```bash
lfm3 audio                  # terminal 1; wait for http://127.0.0.1:8082/health
make demo                   # terminal 2; Compose when available, host binaries otherwise
```

`make demo` chooses the Docker Compose stack when Docker is reachable, otherwise it prints `MODE: host-binary` and runs the three host processes. It never claims Compose ran when it did not.

Open <http://localhost:8000>. The page has a business picker, a live transcript, and three short scripts: book a repair, handle an emergency, move an appointment.

The first start seeds a clean 30-day operations view (14 synthetic calls) so the dashboard has something to show. The evaluation incidents are separate: set `FORGE_VOICE_DASHBOARD_SEED=eval` if you want the full test set with deliberate failures.

## Pages

| Page | Purpose |
|---|---|
| `/` | Try a call; live transcript; demo scripts. |
| `/dashboard` | Calls answered, jobs booked, emergencies, response time and recent calls. |
| `/calls/{id}` | One call: what happened, conversation, tools, timings. |
| `/review` | Weekly quality sample; mark reviewed; draft a test case. |
| `/admin` | Validated business settings for Harborlight and Summit. |
| `/metrics.json` | Machine-readable aggregates. |
| `/health` | Liveness and configuration. |

## Daily commands

| Command | What it does |
|---|---|
| `make health` | Checks LFM3, LiveKit, web and agent readiness. |
| `make logs` | Follows the Compose logs. |
| `make down` | Stops Compose; `./data` and `./recordings` stay. |
| `make reset` | Stops, deletes synthetic calls/bookings/traces/recordings and reseeds the showcase set. |
| `make retention` | Prunes raw call traces and recordings older than 30 days. |
| `make dashboard-seed` | Writes the showcase set; add `MODE=eval` for the full test set. |
| `make release TAG=v1` | Stops writers, tags images and snapshots `./data` for rollback. |
| `make rollback` | Starts the previous tags and restores `./data/backup` when the schema changed. |

## Stop and reset

```bash
# Ctrl-C in the host-binary terminal stops the three processes.
make down                  # Compose path
make reset                 # clean synthetic state and reseed
```

`make reset` is the explicit clean slate. It does not delete `.env.local`, the model, the pinned LiveKit binary or `./data/backup`.

## Change a business

Open `/admin`, choose Harborlight or Summit, edit the validated YAML, and press **Validate and save**. Invalid YAML or an unknown field is rejected before the live config changes. The change applies to new calls.

The page edits the tenant YAML only. It does not create a new business, change code, or edit the evaluation manifest.

## Rollback

1. Before an upgrade: `make release TAG=v1`.
2. If the schema changed, set `FORGE_VOICE_SCHEMA_VERSION` for the new release.
3. `make rollback` reads the previous tag, stops the stack, restores `./data/backup` if needed, and starts the previous images.
4. Run `make health` and one clean booking before declaring the rollback good.

The release stops writers before copying SQLite/WAL files, so the backup is consistent.

## Common failures

| Symptom | Check | Fix |
|---|---|---|
| `LFM3-Audio-2B is not healthy` | `lfm3 status`; `curl 127.0.0.1:8082/health` | `lfm3 audio`; wait for the model; check GPU memory. |
| Port already in use | `ss -ltnup` | `make down`, or stop the process using the port. |
| Docker path fails immediately | `docker info`; `docker compose version` | Start Docker, or use `make demo-local`. |
| Root-owned data after Compose | `ls -ln data recordings tenants` | Set `FORGE_VOICE_UID=$(id -u)` and `FORGE_VOICE_GID=$(id -g)`, rebuild. |
| Browser cannot join | `make health`; `make logs` | Restart the stack; check `LIVEKIT_URL`, key and secret. |
| Agent joins but no audio | Agent log; LFM3 log; microphone permission | Allow the mic; confirm `host.docker.internal:8082`; restart the agent. |
| Token expired | Browser console / web log | Reload the page; tokens are 120 seconds by design. |
| Dashboard empty | `./data`; one live call | Run a call; `make reset` reseeds the showcase set. |
| Admin edit rejected | `/admin` error text | Fix the YAML field; invalid edits never write or reload. |
| Recording missing | `./recordings`; consent flag | The demo keeps text transcripts; audio recording is not enabled by default. |
| `unknown_tenant` | `/token` response | Use a configured business; unknown businesses fail closed. |

## Limits

- Local-only; no phone number, SIP, TURN, hosted URL, real calendar/CRM/SMS, payments, HIPAA/PCI claim or 24/7 on-call. There is no paid provider or paid fallback in this path.
- Typical first audio is about 3 seconds; the slowest measured turn is 5.3 seconds on the 4 GB demo laptop. That is not a production SLA.
- The local 2B model needs short, clean turns. The demo uses one question at a time, ZIP digits one at a time and no long silence.
- Synthetic data only. Dashboard records, raw traces and recordings older than 30 days are pruned.

Training: [training.md](training.md). Handover and support boundary: [handover.md](handover.md). Monitoring: [monitoring.md](monitoring.md).
