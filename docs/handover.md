# Handover checklist and support boundary

**What this is:** what a client receives, what the operator should verify, and what is included for 30 days.
**For:** clients taking over the local demo and the person running the handover.
**Status:** local delivery kit; not a hosted service.

The client owns the repo, the two tenant YAMLs, the local data and the demo environment. The public proof is the audio demo, screenshots and the written case study. A live local demo is by appointment on the builder's laptop.

## Handover checklist

- [ ] The showcase dashboard loads at `/dashboard` and shows a clean 30-day set.
- [ ] The booking audio and emergency audio play and match their transcripts.
- [ ] `make doctor` is green on the target laptop.
- [ ] `make demo` works from a clean checkout, using Compose when available and the host-binary fallback otherwise.
- [ ] `make demo-local` works without Docker; `make demo-compose` works with Docker and a healthy LFM3.
- [ ] One live booking completes: read-back, explicit yes, one booking ID, one confirmation.
- [ ] One emergency call completes: 911-first script, ticket, honest transfer or callback.
- [ ] `make down`, `make reset`, `make logs` and `make rollback` work.
- [ ] `/health` is green; LFM3, LiveKit, web and agent are all ready.
- [ ] `/admin` rejects an invalid edit and saves a valid one; new calls use the change.
- [ ] `/review` can mark a call reviewed and draft a test case.
- [ ] The committed text and audio reports are linked from the README and match the code.
- [ ] This runbook, the training outline and this checklist are included.
- [ ] Previous image tags and `./data/backup` are kept; rollback was rehearsed.
- [ ] The local LiveKit dev secret and any webhook URL are rotated.
- [ ] `.env.local` stays gitignored and out of the repo, logs and screenshots.
- [ ] 30-day synthetic retention is checked; no real customer data is present.
- [ ] The support boundary below is acknowledged in writing.

## 30-day support boundary

**Included for 30 days after handover**

- Bug fixes in the local stack, tools, policy, dashboard, admin editor or docs.
- Deployment help on the target laptop: LFM3 health, ports, `.env.local`, Compose and rollback.
- One tenant config change: identity, hours, services, prices, service area, transfer targets, adapter endpoints, knowledge base or emergency rules.

**Not included**

- New tenants, new services, new integrations (real calendar/CRM/SMS, carrier, payments), workflow changes, extra training, ongoing support or production hardening.
- Cloud transport, a hosted page, SIP/phone numbers or a paid provider path. Those are separate, scoped engagements.
- A production SLA, 24/7 on-call, carrier support, HIPAA/PCI work or a guarantee against model-provider or GPU outages.

## Data, credentials and retention

- Synthetic data only. Names, addresses, phone numbers, calendars and messages are fictional.
- The dashboard, raw `data/calls/*.jsonl` traces and `recordings/` older than **30 days** are pruned at startup and by `make retention`.
- `make reset` deletes synthetic call/booking/trace/recording state and reseeds the showcase set.
- `./data/backup` is the rollback snapshot.
- The demo keeps text transcripts; audio recording is off by default. If enabled, respect the recording opt-out and keep only synthetic audio.
- Rotate the local LiveKit dev secret and any webhook URL after the demo. Never commit `.env.local`, secrets or screenshots containing them.
- The admin page edits tenant YAML only. It has no workflow graph, no code generation and no public bind.

## Known limits to repeat

- Local-only: no Cloud transport, hosted URL, SIP, TURN, real calendar/CRM/SMS, payments, HIPAA/PCI claim, 24/7 on-call, multilingual booking or visual builder.
- The measured demo runs on a 4 GB GPU: typical first audio about 3 seconds, slowest measured turn 5.3 seconds. No production SLA.
- One live audio street-name miss remains in the committed report. The safety checks pass.
- No proactive silence prompt, fragile degraded ZIP recognition and no long-utterance guard. The demo uses clean audio, short turns and digit-by-digit ZIPs.
- The demo is $0 in marginal model cost because it runs locally. Production telephony and hosting are separate costs.

## Sign-off

| Item | Owner | Date |
|---|---|---|
| Local demo runs on the target laptop | Client operator | |
| Booking and emergency calls demonstrated | Builder + client | |
| Admin config change demonstrated | Client operator | |
| Rollback rehearsed and previous tags kept | Builder + client | |
| Secrets rotated and accounts transferred | Builder + client | |
| 30-day support boundary acknowledged | Client | |

Operations: [runbook.md](runbook.md). Training: [training.md](training.md). Evaluation: [evaluation.md](evaluation.md).
