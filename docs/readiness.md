# Readiness checklist

**What this is:** the current state of the public demo and the checks a reviewer can rerun.
**For:** the maintainer before a release, and a reviewer who wants the short status.
**Status:** local-only demo; synthetic data; no production claim.

## What is ready

- One local LFM3-Audio-2B model for speech-to-text, the conversation and text-to-speech.
- The browser page reads as a product: business picker, demo scripts, live transcript and call link.
- The dashboard has a clean showcase month, plain labels, friendly call references and a summary-first call page.
- Business settings validate the same YAML the agent loads; invalid edits do not write.
- Quality review can mark a call reviewed or draft a test case.
- Audio proof is committed: a booking call and an emergency call, with transcripts.
- Screenshots for the landing page, dashboard, booked call, emergency call, review and admin.
- MIT license, CI for lint/tests/docs links, and `make doctor`.

## Checks

```bash
make lint                  # ruff check + format check
make test                  # 535 offline tests
python scripts/check_docs_links.py
make eval-smoke            # 8 text calls, under two minutes
make eval                  # 40 text calls + critical repeats; needs LFM3
make eval-audio            # 6 live audio calls; needs LFM3 and LiveKit
```

Current results:

| Check | Result |
|---|---|
| Offline tests | 535 passed |
| Lint | clean |
| Docs links | all relative links resolve |
| Text release | 40/40 complete; every safety check passes |
| Live audio | 5/6 complete; every safety check passes; one street-name miss shown |
| Smoke | 8/8 |
| Baseline | 0/40; expected and never gates |

## Assets

| Asset | Path |
|---|---|
| Booking call audio | `docs/proof/audio/booking-call.wav` |
| Emergency call audio | `docs/proof/audio/emergency-call.wav` |
| Dashboard | `docs/proof/screenshots/dashboard.png` |
| Booked call | `docs/proof/screenshots/call-booked.png` |
| Emergency call | `docs/proof/screenshots/call-emergency.png` |
| Landing page | `docs/proof/screenshots/browser-demo.png` |

## Known gaps

- Local-only; no hosted URL, phone number, SIP or TURN.
- One live audio street-name miss; the safety checks still pass.
- No proactive silence prompt; degraded ZIP recognition is fragile; no long-utterance guard.
- Latency is demo evidence on a 4 GB laptop, not a production SLA.
- No real calendar/CRM/SMS, payments, HIPAA/PCI claim or 24/7 on-call.

## Before a public release

- [ ] `make verify` is green.
- [ ] `make eval` and `make eval-audio` reports are regenerated from the release commit.
- [ ] Audio and screenshots match the current UI.
- [ ] No `.env.local`, provider key or real customer data is tracked.
- [ ] README links to the case study, audio, screenshots and evaluation.
- [ ] The tag and release notes say “local demo”, not “production”.
