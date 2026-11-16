# AGENTS.md

Guidance for implementation agents working in this repository.

## Read first

- [CONTEXT.md](CONTEXT.md): product boundary, tenants, vocabulary and decisions.
- [CODING_STANDARDS.md](CODING_STANDARDS.md): Python, testing, models, envelopes and security rules.
- [docs/agents/issue-tracker.md](docs/agents/issue-tracker.md): public repo workflow, labels, spec and ticket graph.
- [docs/adr/](docs/adr/): architecture decisions that constrain the first slice.

## Commands

```bash
make corpus        # regenerate deterministic fixtures and hashes
make test          # offline unit tests, no network
make lint          # ruff check + format check
make bootstrap     # download the pinned local livekit-server
make demo          # Compose when Docker is available, host binaries otherwise
make demo-local    # host-binary demo (no Docker); needs LFM3 on 127.0.0.1:8082
make demo-compose  # explicit one-stack Compose deployment
make down reset logs rollback   # local operations; see docs/runbook.md
make health        # LFM3, LiveKit, web and agent readiness
make retention     # prune raw traces/recordings older than 30 days
make release       # stop writers, tag images and snapshot ./data (TAG=v1)
make eval          # 40 text local release run + critical repeats
make eval-audio    # 6 live audio calls on the self-hosted stack
make eval-smoke    # 8 text dev subset, under two minutes
make eval-baseline # naive baseline comparison; never gates
make verify        # lint, tests, docs links and the smoke run
make doctor        # local prerequisite check
```

## Guardrails

- The first slice is local-only: no Cloud transport, SIP, hosted URL, real calendar/CRM/SMS,
  payments or paid fallback.
- The model talks and extracts; deterministic policy owns validation, confirmation, writes,
  emergency classification and handoff.
- Synthetic data only. No secrets, real customer data or employer material.
- Public proof is audio + screenshots. Do not add video files unless the user asks; the
  demo audio is synthetic, not a recording of a human call.
- Unit tests never use the network. Use `FakeProvider` and committed fixtures.
- Work one ticket at a time; do not start a blocked ticket early.
