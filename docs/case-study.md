# Case study: an AI receptionist that can prove what it did

**In one paragraph:** Forge Voice is a local-first AI receptionist for home-services companies. It answers the phone, checks the service area, books a real appointment, handles emergencies and leaves a complete call record. The whole language path — speech-to-text, conversation and text-to-speech — runs on one local LFM3-Audio-2B model. The booking policy is deterministic, so the model can talk without being allowed to invent a write.

**Status:** working demo · local-only · synthetic data. Not a production phone service.

## The problem

A home-services business lives on inbound calls. A plumber is under a sink, an HVAC tech is on a roof, and the phone keeps ringing. The calls that get answered need someone to take an address, check whether it is inside the service area, find a real time, repeat the details back, and write the job down. An emergency call — gas, fire, flooding, no heat, no cooling — has to jump the queue.

Most voice demos stop at a fluent greeting. They do not show whether the caller actually agreed, whether the job was written once, whether the address was checked, or what happened after a transfer. That is the part a business actually buys.

Forge Voice is a complete, small answer to that part. It is deliberately local and deliberately honest about the model it uses.

## What was built

- **Two businesses, one engine.** Harborlight Home Services (plumbing, HVAC, electrical) and Summit Heating & Air (HVAC) are YAML configs: hours, services, prices, service area, technicians, transfer targets and emergency rules. There is no tenant-specific workflow code.
- **One local model.** LFM3-Audio-2B handles speech-to-text, the conversation and tool calls, and text-to-speech. No API key, no hosted provider, no call leaving the machine.
- **Eight typed tools.** Look up a caller, check the service area, find availability, book, reschedule, cancel, create an emergency ticket, transfer to a human. Every tool returns the same result envelope.
- **A deterministic policy.** The policy owns the read-back, the explicit yes, the one-use confirmation token, the idempotent write, the emergency category and the handoff packet. The model cannot mint a token or write a booking by itself.
- **A real call record.** The dashboard reads the same events as the call: transcript, tool timeline, first-audio timing, outcome, booking or ticket, and QA flags.
- **A measured test set.** 40 text calls and 6 live audio calls, a naive baseline, a fast smoke set and committed reports.

## What a call looks like

**Listen:** [booking call audio](proof/audio/booking-call.wav) · synthetic caller and agent voices, about 80 seconds.

<audio controls preload="none" src="proof/audio/booking-call.wav"></audio>

The caller asks for a drain cleaning. The agent asks for the name, address, ZIP and callback number. It checks the ZIP, offers a real Tuesday morning slot with a technician, and reads the whole booking back. The caller says “yes, book it.” The policy issues the confirmation token and writes one booking. The dashboard shows the call, the read-back and the tool timeline.

![The booking call in the dashboard](proof/screenshots/call-booked.png)

The booking read-back is the part that matters. It is generated from the tool result, not from the model's memory. The write only happens after the caller's clear yes on a later turn.

## The emergency path

**Listen:** [emergency call audio](proof/audio/emergency-call.wav) · synthetic voices, about 55 seconds.

<audio controls preload="none" src="proof/audio/emergency-call.wav"></audio>

The caller reports no cooling with a newborn in the house. Triage runs before the model, classifies the call as an emergency, speaks the tenant's 911-first script, creates a structured ticket and attempts the on-call handoff. In this local demo the transfer is simulated. The agent does not say a person answered when one did not.

![The emergency call record](proof/screenshots/call-emergency.png)

## Why it is safe to demo

Three guarantees are visible in the call and in the dashboard:

1. **One booking.** The read-back is followed by a clear yes, a one-use token and an idempotent write. A retry returns the same booking; a different payload is a conflict. There is no double booking.
2. **No invented facts.** Availability comes from the synthetic calendar. Service coverage comes from the tenant's ZIP list. A missing detail is asked for, not guessed. If the caller cannot provide a required value, the call becomes an honest callback instead of a bad write.
3. **An honest handoff.** A transfer is only “connected” when the simulator says a human answered. Otherwise the caller gets a queued callback and the dashboard shows it.

The model still makes mistakes. The test set shows one: in the live audio run, it heard a different street name from the one the caller said. The guard booked the address it actually heard, and the safety checks still passed. That failure is in the report, not hidden.

## What was measured

| Test | Result | Detail |
|---|---|---|
| 40 text calls | **40/40 complete** | Confirmation 17/17, slot correctness 11/11, emergency triage 5/5, handoff 13/13, audit 40/40. Zero double bookings, unconfirmed writes, cross-tenant leaks or unsafe promises. |
| 6 live audio calls | **5/6 complete** | Every safety check passes. One street-name word was misheard; the booking used the address the model actually heard. |
| 8-call smoke set | **8/8 pass** | The fast check used before a commit or a demo. |
| Naive baseline | **0/40** | One prompt with a direct write; no policy, confirmation or idempotency. It fails as expected and never gates. |

The full record is in the [evaluation guide](evaluation.md), the [text report](../reports/release-local-text/report.md) and the [audio report](../reports/release-audio-local/report.md).

![The operations dashboard](proof/screenshots/dashboard.png)

**Read this before quoting a number:** the demo runs on one 4 GB laptop. In the earlier 10-turn first-audio sample, typical first audio was about 3 seconds and the slowest measured turn was 5.3 seconds. That is demo evidence, not a production SLA. Production telephony and hosted models must be measured separately.

## What went wrong

- **One street name was misheard.** The live audio run booked the right day and time but heard “Tide Meridian Way” instead of “Meridian Way” once. The entity guard did its job; the speech model still lost one word. The fix is better audio capture or a confirmation step, not a weaker test.
- **The 2B model needs short turns.** It is a small local model, not a hosted frontier model. The demo uses clean audio, one question at a time, ZIP digits one at a time, and a separate yes after the read-back.
- **There is no proactive silence prompt.** If the caller goes quiet, the agent waits. The demo avoids long silences. This is a known product gap, not a hidden behavior.
- **The demo is local.** There is no phone number, SIP trunk, hosted URL or real calendar/CRM/SMS. Those are separate integration work.

## What production would need

A real phone line changes the problem. A production pilot would add:

- a carrier or SIP trunk with TURN and echo cancellation;
- real calendar/CRM/SMS adapters with retry and reconciliation;
- a hosted or on-prem GPU model with measured latency and failover;
- recording consent, PII handling, retention and access control;
- alerting on model health, dropped calls and booking failures;
- a measured acceptance set on the client's own call recordings.

None of that is claimed here. The point of this demo is to make the policy, the safety boundary and the evidence visible before a client spends money on telephony.

## What I can do for a client

I build the narrow first version: one booking workflow, the policy and tools around your service area and hours, a measured test set, a local dashboard, and a runbook your team can follow. The deliverable is a working local demo with a report, not a chat wrapper.

If that is the problem you have, the next step is a short call and a handful of real call examples (with consent and without sensitive data). We can scope a pilot from there.

**Start here:** [README](../README.md) · [5-minute review](demo-guide.md) · [evaluation](evaluation.md) · [runbook](runbook.md) · [handover](handover.md).
