# Forge Voice

**An AI receptionist for home-services companies. It answers the phone, books the visit, handles emergencies, and shows exactly what happened — on one local 2B model.**

**Status:** working demo · local-only · synthetic data. This is not a production phone service.

**Start here:**

- **Hear it work:** [booking call audio](docs/proof/audio/booking-call.wav) · [emergency call audio](docs/proof/audio/emergency-call.wav)
- **See the result:** [landing page](docs/proof/screenshots/browser-demo.png) · [dashboard](docs/proof/screenshots/dashboard.png) · [booked call](docs/proof/screenshots/call-booked.png)
- **Read the story:** [case study](docs/case-study.md) · [5-minute review guide](docs/demo-guide.md)
- **Run it:** [quickstart](#run-it-locally) · [runbook](docs/runbook.md)

## The problem

A small home-services business misses calls while the team is on a job. Every missed call can be a lost booking. The person who does answer has to take the address, check the service area, find a real time, repeat the details back, and write the job down. Emergencies raise the stakes: a gas smell or a newborn in a hot house cannot wait for a callback.

Most voice-agent demos show a fluent first sentence and stop there. They do not show the hard parts: did the caller agree to the booking, did the agent write it once, did it check the address, did it hand off an emergency, and can anyone explain what happened afterwards?

Forge Voice is a small, complete answer to those questions. It is a working local demo, not a claim that a 2B model is ready for every real phone line.

## What it does

- Answers with the business name, says it is an AI, and offers a person at any time.
- Checks the service area before it offers a time.
- Collects the caller's name, address, ZIP and callback number.
- Offers real open slots from a synthetic calendar, never an invented time.
- Reads the full booking back and waits for a clear “yes”.
- Commits exactly one booking, with one confirmation message.
- Handles gas, fire, flooding, no heat and no cooling before the model speaks: 911-first script, structured ticket, on-call transfer or callback.
- Moves or cancels an existing booking without double-writing.
- Leaves a transcript, tool timeline, timing and outcome in the dashboard.

All of that runs on one local LFM3-Audio-2B model. Speech-to-text, the conversation and tool calls, and text-to-speech all use the same model. The demo needs no API key and sends no call to a hosted provider.

## Listen to a demo call

**[Booking call — Harborlight Home Services](docs/proof/audio/booking-call.wav)** · synthetic caller and agent voices, about 80 seconds.

<audio controls preload="none" src="docs/proof/audio/booking-call.wav"></audio>

The caller asks for a drain cleaning. The agent collects the details, checks the calendar, reads the booking back, and waits for a yes. The transcript is in [docs/proof/audio/booking-call.json](docs/proof/audio/booking-call.json).

**[Emergency call — Summit Heating & Air](docs/proof/audio/emergency-call.wav)** · synthetic voices, about 55 seconds.

<audio controls preload="none" src="docs/proof/audio/emergency-call.wav"></audio>

The caller reports no cooling with a newborn in the house. The emergency path runs before the model: the 911-first script, a ticket and an on-call handoff. The transfer is simulated in this local demo; the agent does not claim a human answered.

## A booking call, step by step

| Who | What happens |
|---|---|
| Caller | “Hi, I need a drain cleaning.” |
| Agent | Asks for name, service address, ZIP and callback number. |
| Caller | “Sam Rivera, 12 Alder Street, San Francisco, 94107.” |
| Agent | Checks that the ZIP is in the service area and asks for a day. |
| Caller | “Tuesday morning would be great.” |
| Agent | Offers real slots from the calendar, with the technician's name. |
| Caller | Picks one. |
| Agent | Reads back the service, date, time, technician, address and phone. |
| Caller | “Yes, book it.” |
| Policy | Issues a one-use confirmation token and writes one booking. |
| Agent | Says “Booked”, queues one confirmation, and the call appears in the dashboard. |

The important part is the order. The model can talk, but it cannot write a booking on its own. It must ask for a read-back, the caller must say yes, and the policy must issue the token inside the same call. A retry returns the same booking instead of creating a second one.

## Why it is different

**The model talks. The rules decide.** LFM3-Audio-2B understands the caller and speaks the reply. The booking policy owns intent, confirmation, writes, emergency classification and handoff. That is why the demo can promise “one booking” and mean it.

**One local model, end to end.** The same model handles speech-to-text, the conversation and tool calls, and text-to-speech. There is no second provider to configure, no key to leak and no per-minute bill. The demo runs on a 4 GB laptop GPU.

**Emergencies do not depend on the model.** Triage is deterministic and runs before the model can reply. A gas or no-cooling call gets the tenant's 911-first script, a structured ticket and an honest transfer or callback.

**Every call leaves a record.** The dashboard is built from the same events as the call. You can open a call and see the transcript, the tools, the timings and the exact outcome. The evaluation uses the same policy and tools.

## What we measured

The demo has two test sets. Text calls exercise the policy, tools and extraction quickly. Audio calls run the full browser → LiveKit → agent → LFM3 path.

| Test | Result | What it means |
|---|---|---|
| 40 text calls | **40/40 complete**; every safety check passes | Confirmation 17/17, slot correctness 11/11, emergency triage 5/5, handoff 13/13, audit 40/40. Zero double bookings, unconfirmed writes, cross-tenant leaks or unsafe promises. |
| 6 live audio calls | **5/6 complete**; every safety check passes | One street-name word was misheard by the speech model. The booking still used the address it actually heard; the safety checks held. |
| 8-call smoke set | **8/8 pass** | The fast check used before a commit or demo. |
| Naive baseline | **0/40** | One prompt with a direct write, no policy or confirmation. It fails as intended and never gates. |

Read the full record: [evaluation](docs/evaluation.md) · [text report](reports/release-local-text/report.md) · [audio report](reports/release-audio-local/report.md).

**Caveat:** this is a local demo measured on one 4 GB laptop. The audio set is six short live calls on the demo laptop. In the earlier 10-turn first-audio sample, typical first audio was about 3 seconds and the slowest measured turn was 5.3 seconds. That is not a production SLA or a phone-line benchmark.

## Run it locally

You need a Linux laptop with a GPU that can run the local model, Python 3.12+, and either Docker Compose or the host-binary fallback. The model server is `lfm3`; the rest is in this repo.

```bash
make install          # Python packages and demo extras
make bootstrap        # pinned, checksum-verified LiveKit server
cp .env.example .env.local
lfm3 audio            # terminal 1: local LFM3-Audio-2B on 127.0.0.1:8082
make demo             # terminal 2: LiveKit, web app and agent
```

Open <http://localhost:8000>, choose a business, and press **Start call**. The same app serves:

| Page | What it is |
|---|---|
| `/` | Try a call, see the script and the live transcript. |
| `/dashboard` | Calls answered, jobs booked, emergencies, response time and recent calls. |
| `/calls/{id}` | One call: what happened, the conversation, tools and timings. |
| `/review` | A weekly quality sample and draft test cases. |
| `/admin` | Validated business settings for the two synthetic tenants. |

If something is missing, run:

```bash
make doctor
```

It checks Linux, Python, curl, Docker, the pinned LiveKit server, the local model health, the GPU and the ports, then prints the exact next step.

## Limits

1. **Local-only demo.** There is no hosted URL, phone number, SIP trunk, real calendar/CRM/SMS, payment or 24/7 on-call. A live call runs on the builder's laptop by appointment.
2. **Not a production SLA.** The earlier 10-turn sample measured p95 first audio at 5.3 seconds on a 4 GB GPU. Production telephony and hosted models must be re-measured before quoting a number.
3. **Small-model edges are real.** The audio test has one street-name miss. The demo uses short, clean turns, ZIP digits one at a time and no long silence. There is no proactive “are you still there?” prompt yet.
4. **Synthetic data only.** Names, addresses, phone numbers, calendars and messages are fictional. The dashboard keeps text transcripts, not call audio.

## For clients

If this is the kind of problem you have, the useful next step is a small pilot, not a big platform. I scope one booking workflow, build the policy and tools around your real service area and hours, run a measured test set, and hand over the dashboard, runbook and support boundary. The demo is deliberately narrow: one call flow, two businesses, one local model.

Read the [case study](docs/case-study.md) for the full story, or the [handover](docs/handover.md) for what a delivery includes.

## How it works

```mermaid
flowchart LR
  browser["Browser<br/>localhost:8000"] --> web["FastAPI app<br/>token · dashboard · review · admin"]
  browser <-->|WebRTC| lk["Self-hosted LiveKit<br/>ws://localhost:7880"]
  lk <-->|WebRTC| agent["LiveKit agent worker"]
  agent -->|OpenAI-compatible HTTP| lfm3["LFM3-Audio-2B<br/>host GPU · STT + LLM + TTS"]
  agent -->|call events| data[("SQLite + JSONL<br/>./data")]
  web -->|read-only| data
```

The browser gets a 120-second token whose metadata carries a server-signed business claim. The agent verifies the signature, expiry and room before any policy state exists. An unknown or tampered claim fails closed.

The policy is plain deterministic code. It owns the call state, the read-back, the one-use confirmation token, the idempotent write, emergency triage and the handoff packet. The model is the language layer, not the decision layer. The same policy and tools run in the browser demo, the dashboard seed and the evaluation.

## Docs

| If you are… | Start with |
|---|---|
| A recruiter or reviewer | [5-minute review guide](docs/demo-guide.md) · [case study](docs/case-study.md) · [audio](docs/proof/audio/booking-call.wav) |
| A client | [case study](docs/case-study.md) · [handover](docs/handover.md) · [limits](#limits) |
| An engineer | [learning map](docs/learning-map.md) · [evaluation](docs/evaluation.md) · [ADRs](docs/adr/) |
| An operator | [runbook](docs/runbook.md) · [monitoring](docs/monitoring.md) · [training](docs/training.md) |
| Checking readiness | [readiness checklist](docs/readiness.md) |

Synthetic data only. No real customer data, recordings or paid fallback. MIT licensed.
