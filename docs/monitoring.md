# Monitoring and quality review

**What this is:** the local dashboard, the call record, the alert rules and the weekly review loop.
**For:** operators running the demo and clients checking what happened.
**Status:** local-only; synthetic data; read-only for call records.

## Start

```bash
make demo             # the web app is part of the demo stack
# or
make dashboard        # start the dashboard alone on 127.0.0.1:8000
make dashboard-seed   # write the showcase set, then exit
```

The browser page is `/`; the dashboard is `/dashboard`. The same FastAPI app serves both. There is no public bind and no hosted service.

The first start seeds a clean showcase month: 14 synthetic calls with a mix of bookings, one reschedule, one cancellation, two emergencies, pricing questions and three honest callbacks. Set `FORGE_VOICE_DASHBOARD_SEED=eval` if you want the full evaluation set with deliberate failures, or `=0` to disable seeding.

## Routes

| Route | Purpose |
|---|---|
| `/dashboard` | Calls answered, jobs booked, emergencies, response time and recent calls. |
| `/calls/{id}` | One call: what happened, conversation, tools, timings and raw details. |
| `/metrics.json` | Machine-readable aggregates. |
| `/review` | Ten-call weekly sample; mark reviewed; draft a test case. |
| `/admin` | Validated business settings. |
| `/health` | Liveness and configuration. |

## What the numbers mean

| Metric | Plain meaning |
|---|---|
| Calls answered | Total synthetic calls in the window. |
| Jobs booked | Calls ending in a booked or rescheduled visit. |
| Emergencies handled | Calls that created an emergency ticket and a truthful handoff. |
| Resolved without transfer | Calls finished without a live human transfer: bookings, changes, cancellations, information and successful emergency tickets. |
| Transfer rate | Calls with a connected human transfer. |
| Slot accuracy | Checked bookings whose service, ZIP and slot match the request. |
| Typical first response | Median caller-perceived first audio: speech-to-text, the model's first token, tool time and the first speech frame. |
| Emergency triage | Emergency calls with the right category, 911-first script, ticket and handoff. |
| Cost per call | $0 in the local demo because the model runs on the demo GPU. |

Every rate also reports the numerator, denominator and sample count in `/metrics.json`.

## Alerts

The dashboard evaluates these thresholds on the visible calls:

| Alert | Threshold | Severity |
|---|---|---|
| Slow first response | p95 over 6,000 ms | warning |
| Slot accuracy failure | any checked booking with a wrong service, ZIP or slot | critical |
| Tool error rate | over 2% of tool calls | critical |
| Booking write failure | over 1% of write calls | critical |
| Emergency handoff failure | any emergency call without a correct ticket and truthful handoff | critical |
| Cross-tenant or auth anomaly | any cross-tenant, ownership or unauthorized-write flag | critical |

The showcase seed has no active alerts. The evaluation seed includes deliberate incidents for engineering; do not use it as the client first screen.

Alert evaluation runs at startup and on the explicit **Evaluate alerts** action. A `GET /dashboard` is read-only: it does not write `alerts.jsonl` and does not send a webhook. Only new alerts are appended.

The optional webhook is off by default. `FORGE_VOICE_ALERT_WEBHOOK` can point at a Discord or Telegram webhook over HTTPS. The payload contains aggregate counts and call IDs, not transcripts or phone numbers.

## Weekly review

Open `/review` for a ten-call sample:

1. **Mark reviewed** records the call in `data/monitoring/review.json`.
2. **Create test case** writes a draft YAML under `data/monitoring/scenario_candidates/`. The draft carries the caller turns and a corrected target, not the observed failure as expected behavior.
3. Run `make eval-smoke` after reviewing the drafts.

The web page does not launch a subprocess from a request; the review script and Make target own that step.

## Retention and privacy

- Synthetic data only. No real customer records, phone numbers or recordings.
- Dashboard calls older than 30 days are excluded and pruned at startup.
- Raw `data/calls/*.jsonl` traces and `recordings/` older than 30 days are pruned by the same startup job and by `make retention`.
- Recording opt-out calls show a text-only notice; the dashboard never renders an audio player or claims a recording exists.
- The dashboard is read-only for call data. Writes are limited to the seed cache, the alert log and the review/candidate files.

## Admin

`/admin` edits one business YAML at a time with the same schema the agent loads. A valid edit is written atomically and reloads the registry; invalid YAML or a changed tenant ID is rejected without touching the live config. Business identity, hours, services and prices, service area, transfer targets, integrations and emergency rules are editable. New tenant IDs and workflow code are not.
