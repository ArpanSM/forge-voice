# ADR 0002: Deterministic corpus and provider seam

- **Status:** accepted
- **Date:** 2026-11-07
- **Ticket:** #3

## Context

Later tickets need stable tenants, seed state and scenarios across demos, tests and
evaluation runs. The model is a replaceable language layer; policy, tools and tests must
not depend on which local model build is loaded.

## Decision

- Tenant YAML and the scenario manifest are hand-authored sources of truth. A validating
  loader fails closed on schema, tenant, service-area or split violations.
- `make corpus` derives seed customers/bookings/slots/calls, caller scripts, audio
  placeholders and a SHA-256 manifest under `fixtures/corpus/`. Generation uses a fixed
  anchor date and sorted output; no wall clock or randomness.
- Typed tools use one common result envelope with stable error codes (implemented in #4);
  scenario records keep their own expected/actual result shape.
- `ChatProvider` is the provider seam. `FakeProvider` is deterministic and offline for unit
  tests. The LFM3 adapter accepts an injected HTTP transport and is not exercised over the
  network in unit tests.

## Consequences

- Re-running `make corpus` is a no-op in git and hash-stable.
- A model swap cannot bypass policy or fixtures.
- Network adapters are testable with an in-process stub transport.
