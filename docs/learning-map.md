# Learning map

**What this is:** a reading path through the hard parts of Forge Voice: turn-taking, tools, confirmation, emergency triage, multi-tenancy, evaluation and monitoring.
**For:** engineers reviewing the code, and anyone who wants to explain how the demo works.
**Status:** matches the local-only demo and the committed reports.

Read [CONTEXT.md](../CONTEXT.md) for the vocabulary first. Each section follows the same shape: **idea → where it lives → what to run → what can still go wrong.**

## 1. One local model and turn-taking

**Idea.** A voice agent is not a chat loop. Endpointing decides when the caller has finished, interruptions decide when the agent must stop, and the model has to produce a useful first token quickly enough for speech.

**Where it lives.**

- `src/forge_voice/runtime/session.py` — the typed `SessionPlan`: one local LFM3 endpoint for STT, LLM and TTS, plus VAD, interruption and endpointing settings. It rejects a non-local base URL.
- `src/forge_voice/runtime/livekit_agent.py` — builds the real `AgentSession` with Silero VAD, `TurnHandlingOptions` and `InterruptionOptions`, and exposes the eight typed tools.
- `src/forge_voice/runtime/audio_session.py` — the transport-independent call state; it does not know whether audio came from WebRTC or a text turn.

**What to run.** `make demo-smoke` for a scripted booking, `SMOKE_MODE=barge-in` for an interruption, and `SMOKE_MODE=barge-in-booking` for an interruption mid-booking.

**What can go wrong.** The 500 ms target is not met. The first 3 seconds are an echo-cancellation warm-up. There is no long-utterance turn-taking guard, so a very long caller turn can split at VAD boundaries. The demo uses short turns.

## 2. Typed tools and one result shape

**Idea.** The model may choose a tool, but it cannot invent a write. Every tool returns the same envelope, so the model, dashboard and evaluation read one shape.

**Where it lives.**

- `src/forge_voice/tools/registry.py` — exactly eight tools: `lookup_customer`, `get_service_area`, `get_availability`, `book_appointment`, `reschedule_appointment`, `cancel_appointment`, `create_emergency_ticket`, `transfer_to_human`.
- `src/forge_voice/tools/envelope.py` — success `{ok, data, request_id}` and failure `{ok: false, error: {code, message, retryable, details?}, request_id}`. Stable error codes; no stack traces.
- `src/forge_voice/runtime/livekit_agent.py` — the typed function-tool wrappers the model sees.

**What to run.** `python3.12 -m pytest tests/test_tools.py` for the envelope and error tests; `make eval` for the same tools behind 40 calls.

**What can go wrong.** A tool result can be correct while the model speaks a different claim. The read-back is generated from the tool result, and the scorer checks the final state, not the wording.

## 3. Confirmation, idempotency and one booking

**Idea.** A booking needs an explicit yes, a one-use token and an atomic write. A retry must return the same booking, not create a second one.

**Where it lives.**

- `src/forge_voice/policy/state.py` — `CallState`, `CallIntent`, `CallOutcome`, confirmation token, offered/confirmed slot.
- `src/forge_voice/policy/conversation.py` — intent classification, confirmation phases, token issuance and payload binding.
- `src/forge_voice/policy/confirmation.py` — the policy-issued, single-use token (120 seconds, bound to tenant + call + intent + target + payload). The model cannot mint it.
- `src/forge_voice/policy/booking.py` — slot check and write in one SQLite transaction; server-derived idempotency key `tenant:call:intent:target`. Same key + same payload returns the same booking; different payload is a conflict.
- `src/forge_voice/adapters/sqlite.py` — the atomic adapter and slot/booking tables.

**What to run.** `make text-demo`, `text_confirm_refusal_01`, `text_duplicate_01` and `text_timeout_01`. The checks are zero double bookings, zero unconfirmed writes and 100% confirmation accuracy.

**What can go wrong.** The model can ask for confirmation at the wrong moment. The policy refuses the write; the evaluation records the failed task. The local 2B model sometimes needs a detail repeated; the policy still will not write without the token.

## 4. Emergency triage and honest handoff

**Idea.** Emergency classification is deterministic and runs before the model. The agent speaks the tenant's 911-first script, creates a structured ticket and attempts a transfer. It never claims a transfer succeeded before a human answers.

**Where it lives.**

- `src/forge_voice/policy/emergency.py` — tenant categories, severity, vulnerable-occupant escalation and the safety script.
- `src/forge_voice/runtime/audio_session.py::emergency_step` and `create_emergency_ticket` — ticket creation, one missing-detail prompt, then handoff.
- `src/forge_voice/policy/handoff.py` — `HandoffPacket.missing_fields()`; name, phone, address, service, summary, reason and ticket/booking are required.
- `src/forge_voice/tools/registry.py::_transfer_to_human` — live vs callback mode, target selection, no false connected status.
- `src/forge_voice/transfer.py` — the synthetic transfer simulator (connected, no answer, queued callback).

**What to run.** `SMOKE_MODE=emergency SMOKE_TENANT=summit make demo-smoke`, the `text_emergency_*` calls, and `audio_emergency_01` in the audio report.

**What can go wrong.** The audio run has one genuine speech-recognition failure (`audio_readback_01`), not an emergency failure. The emergency path passes its checks. The transfer is simulated; the dashboard says so.

## 5. Two businesses, one engine

**Idea.** One engine, two configs. Business identity comes from a signed claim, and an unknown business fails closed. There is no tenant-specific workflow code.

**Where it lives.**

- `tenants/harborlight.yaml` and `tenants/summit.yaml` — identity, persona, hours, services, prices, service area, transfer targets, adapters, knowledge base and emergency rules.
- `src/forge_voice/tenants/models.py` — strict Pydantic schema; unknown fields are rejected.
- `src/forge_voice/web/claims.py` — 120-second HMAC claim bound to business, call, room and expiry.
- `src/forge_voice/runtime/claim_validation.py` — verifies the claim in the agent; a missing, tampered or wrong-room claim shuts the job down.
- `src/forge_voice/tools/registry.py` and `src/forge_voice/adapters/sqlite.py` — every read and write is scoped to one business.

**What to run.** `make corpus-check`, the tenant loader tests, `make demo` with either business, and `make eval` (both businesses appear).

**What can go wrong.** The browser claim is participant-mutable metadata; the room binding is what prevents reusing another business's otherwise valid claim. The second business is a synthetic proof of the path, not production onboarding.

## 6. Evaluation: a small set of hard questions

**Idea.** Quality is measured, not asserted. The manifest is the source of truth; the runner never sees expected labels. The baseline is deliberately naive and never gates.

**Where it lives.**

- `scenarios/manifest.yaml` — 40 text + 10 audio scenarios, dev/held-out/smoke splits, expected tools/state and safety labels.
- `src/forge_voice/eval/loader.py` — validates the manifest, separates the scorer-only held-out view, writes the held-out manifest hash.
- `src/forge_voice/eval/fixed.py` — the full policy/tool pipeline for text and audio.
- `src/forge_voice/eval/baseline.py` — one prompt, direct write, no tools/policy/confirmation.
- `src/forge_voice/eval/scoring.py` — the safety checks and the task-completion threshold.
- `src/forge_voice/eval/report.py` — JSON source of truth and generated Markdown.

**What to run.** `make eval` (40 text), `make eval-audio` (6 live audio), `make eval-smoke` (8), `make eval-baseline` (the comparison).

**What can go wrong.** The local model is small. The text set now completes 40/40 after the rules were made authoritative over model guesses; the audio set completes 5/6 because one street name was misheard. The held-out labels are not used for prompt tuning.

## 7. Monitoring and the review loop

**Idea.** The dashboard reads the same events as the call. It is not a mock. A bad call can become a test case.

**Where it lives.**

- `src/forge_voice/events/models.py` — `CallRecord`, the read model shared by the dashboard, metrics and review.
- `src/forge_voice/monitoring/service.py` — the read seam.
- `src/forge_voice/monitoring/metrics.py` — aggregate definitions.
- `src/forge_voice/monitoring/alerts.py` — thresholds and the append-only alert log.
- `src/forge_voice/monitoring/page.py` — dashboard, call detail and review pages.
- `src/forge_voice/monitoring/seed.py` — `showcase` for the public demo; `eval` for the engineering set with deliberate failures.

**What to run.** `make dashboard`, `make review-smoke CALL_ID=...`, and one live call.

**What can go wrong.** A dashboard with the evaluation seed shows deliberate failures and alerts. Use the default showcase seed for a client demo. The dashboard is read-only for call data; it does not re-run policy or rewrite a booking.
