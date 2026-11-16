# Local voice demo

**What this is:** the host-binary setup for the browser call, without Docker.
**For:** engineers running the demo on the local GPU laptop.
**Status:** fallback path; [runbook.md](runbook.md) covers the Compose path and operations.

The browser talks to a self-hosted LiveKit server. One local LFM3-Audio-2B model handles speech-to-text, the conversation and text-to-speech. There is no Cloud transport, SIP, TURN or paid provider.

## 1. Prerequisites

- Linux x86_64 or arm64, Python 3.12+.
- LFM3-Audio-2B on the host GPU at `http://127.0.0.1:8082`. Start it with `lfm3 audio`; check `curl http://127.0.0.1:8082/health`.
- No Docker required. `make bootstrap` downloads the pinned LiveKit server into `.tools/livekit-server` and verifies the archive and installed binary against pinned SHA-256 values.

## 2. Install and start

```bash
make install
make bootstrap
cp .env.example .env.local
scripts/prepare_local_env.sh .
make doctor

lfm3 audio       # terminal 1
make demo-local  # terminal 2; host binaries, no Docker
```

Open <http://localhost:8000>. The page discloses the AI and the recording, then mints a 120-second signed business claim when you press **Start call**.

Ports:

| Piece | Address |
|---|---|
| Browser page + token endpoint | `http://127.0.0.1:8000` |
| LiveKit signal/WebRTC | `ws://localhost:7880`, TCP 7881, UDP 50000–60000 |
| LFM3 STT/TTS/LLM | `http://127.0.0.1:8082` |

Logs: `data/demo/livekit.log`, `data/demo/web.log`, `data/demo/agent.log`. Per-call traces: `data/calls/<call_id>.jsonl`.

`scripts/prepare_local_env.sh` writes `.env.local` with a random `LIVEKIT_API_SECRET` and the local `devkey`, or fills an empty secret in a copied `.env.example`. The file is gitignored and mode 0600. The server receives the key/secret through `LIVEKIT_KEYS` in its environment, never through argv.

## 3. One model, three jobs

| Job | Model |
|---|---|
| Speech-to-text | LFM3-Audio-2B |
| Conversation and tool calls | LFM3-Audio-2B |
| Text-to-speech | LFM3-Audio-2B |

No external model is configured. The session plan rejects a non-local LFM3 base URL, so a typo cannot silently send audio to a hosted service.

## 4. Demo script

Use clean audio, short turns, and ZIP/phone digits one at a time.

**Book (Harborlight):**

1. “Hi, I need a drain cleaning.”
2. “My name is Sam Rivera.”
3. “My address is 12 Alder Street, San Francisco. The ZIP is nine, four, one, zero, seven.”
4. “My phone is four one five, five five five, zero one zero one.”
5. “What times do you have on Tuesday morning?”
6. Pick one offered slot.
7. Hear the read-back, then say “Yes, book it.” exactly once.

Expected: one booking, one queued confirmation, no second write if the yes is repeated.

**Emergency (Summit):** say “Our AC is out and it is ninety-eight degrees upstairs. I have a newborn baby.” Triage runs before the model, creates a no-cooling ticket, speaks the 911-first script, and transfers or queues the on-call callback. The transfer is simulated; the agent does not claim a live person answered.

**Reschedule (Harborlight):** “I need to move my appointment.” Give “Sam Rivera, 12 Alder Street, 94107”, then “Tuesday at 11 would be better.” Hear the read-back and say “Yes, that’s the one.”

**Silence:** the agent does not proactively prompt “Are you still there?” in this demo. Speak again to continue.

**Barge-in:** while the agent is speaking, interrupt with a short phrase. The agent stops after about 0.3 seconds of speech and answers again. The first 3 seconds are an echo-cancellation warm-up where LiveKit disables interruptions by default.

## 5. Automated verification

With the stack running:

```bash
make demo-smoke                                  # booking
SMOKE_MODE=emergency SMOKE_TENANT=summit make demo-smoke
SMOKE_MODE=barge-in make demo-smoke
SMOKE_MODE=barge-in-booking make demo-smoke      # interrupt mid-booking, then commit
```

The smoke drives the real `/token` endpoint and the LiveKit room, checks agent audio frames, the trace state and exactly one booking. It is a smoke check, not a unit test. `make test` is offline and needs no LiveKit, LFM3 or network.

## 6. Audio fixtures and demo audio

- `scenarios/audio_scripts.yaml` is the caller-script source for the ten evaluation audio scenarios.
- `make audio-fixtures` regenerates the WAVs with LFM3 TTS and fixed seeds.
- `make audio-check` verifies the committed WAV hashes offline.
- The two public demo recordings in `docs/proof/audio/` are built by `scripts/make_demo_audio.py`; they are synthetic voices, not recordings of a human call.

## 7. Troubleshooting

| Symptom | Check |
|---|---|
| `LFM3-Audio-2B is not healthy` | Run `lfm3 audio`; the service auto-unloads after 15 minutes idle. |
| Port 7880 already in use | Stop the old `livekit-server` before `make demo`. |
| Page loads but no agent joins | Check `data/demo/agent.log` for `registered worker` and `data/demo/livekit.log` for `worker registered`. |
| Agent shuts down with `tenant claim rejected` | The browser token metadata is missing or tampered; mint a fresh token from the page. |
| No agent audio | Allow autoplay/microphone permission, then press Start call again. |
| Agent asks for a detail it already heard | Known 2B extraction limit; repeat the detail. The policy still refuses an unconfirmed write. |
| Street name is wrong in the read-back | Known speech-recognition limit, shown in the audio report. Say the address again or correct it before the yes. |

## 8. What this path does not add

No SIP, Cloud transport, hosted URL, TURN or paid STT/TTS/LLM. No real calendar/CRM/SMS, payments or production SLA. The Compose path is in [runbook.md](runbook.md).
