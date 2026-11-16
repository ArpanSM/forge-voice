# Five-minute training outline

**Audience:** client staff who will run the local demo and edit a business config.
**Format:** this outline plus the booking/emergency audio and the screenshots. No live training is included in this demo.
**Status:** local-only demo; not a production phone service.

| Time | Section | Show | Say |
|---|---|---|---|
| 0:00–1:00 | What this is | `/` | “This is an AI receptionist for a home-services business. It answers, books a real slot, handles emergencies and leaves a record. It runs on one local 2B model; no call leaves the machine.” |
| 1:00–2:00 | A booking | `/` and the booking audio | “The agent asks for the name, address, ZIP and phone. It checks the ZIP, offers real times, reads the booking back, and waits for a clear yes. One booking, one confirmation.” |
| 2:00–3:00 | The record | `/dashboard` and `/calls/{id}` | “Calls answered, jobs booked, emergencies and response time are on the first screen. Open a call to see what happened, the conversation and the tools it used.” |
| 3:00–4:00 | Business settings | `/admin` | “Choose a business, edit the validated config, save. Invalid YAML is rejected. The change applies to new calls. The page never edits code or creates a business.” |
| 4:00–4:45 | Emergency and handoff | emergency audio and `/calls/{id}` | “Gas, fire, flooding, no heat or no cooling go through deterministic triage before the model. The caller gets the 911-first script, a ticket and an honest transfer or callback.” |
| 4:45–5:00 | Limits and support | runbook | “Local-only, synthetic data, no production SLA. Thirty-day retention. `make reset` reseeds; `make down/logs/rollback` are in the runbook. The 30-day support window covers bug fixes, deployment help and one config change.” |

## Before the demo

1. Run `make doctor`; fix any MISS.
2. `lfm3 audio`; wait for `http://127.0.0.1:8082/health`.
3. `make demo`; confirm `/health` and `make health` are green.
4. Use synthetic names only; never show a real number, key or `.env.local`.
5. Open `/dashboard` once so the showcase set is seeded.

## After handover

Point staff at [runbook.md](runbook.md) and [handover.md](handover.md). The weekly quality loop is `/review` plus `make eval-smoke`; it turns a bad call into a draft test case, not a live prompt edit.
