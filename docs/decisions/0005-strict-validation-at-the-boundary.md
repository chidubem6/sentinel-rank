# 0005 — Strict Validation At The Boundary

**Status:** Accepted
**Date:** 2026-08-06

## Context

[ADR 0001](0001-canonical-event-schema.md) defines ten fields as SentinelRank's canonical
authentication event. That document describes the shape; it does not say how strictly the
shape is enforced, or what happens to data that almost fits.

The class implementing it (`sentinel_rank.domain.events.AuthenticationEvent`) sits at the
system boundary. Provider adapters translate raw payloads into it, and everything downstream —
rules, enrichment features, scoring, storage — consumes the result without re-checking it.
Whatever this class accepts becomes what the rest of the system believes to be true.

Four choices about strictness follow from that, and each one trades tolerance of imperfect
input against the cost of a defect surviving undetected.

Some terms used below, defined once:

- **Validation** — checking incoming data against a declared shape before anything else is
  allowed to use it.
- **Adapter** — the provider-specific translator described in
  [ADR 0002](0002-ingestion-ports-and-adapters.md), which turns one vendor's JSON into our
  canonical event.
- **Timezone-aware timestamp** — a time that names its offset from UTC (`14:30:00Z`,
  `16:30:00+02:00`). A timestamp without one is *naive*, and does not identify an instant.
- **Immutable** — cannot be changed after it is created; an attempt to do so raises an error.

## Decision

The canonical event validates strictly in four specific ways.

### 1. Unknown fields are rejected

An event carrying any field outside the ten in ADR 0001 fails validation, with the offending
field named in the error.

A provider payload has dozens of fields and an adapter maps ten of them. If an eleventh
arrives, the adapter is doing something we did not agree to — most likely a naming mistake
such as emitting both `sourceIp` and `source_ip`. Under the alternative, silently discarding
extras, that adapter would run looking healthy while a field the rules depend on was quietly
absent, disabling detection for one provider only. That is precisely the failure mode ADR 0001
was written to prevent, so it fails loudly instead.

### 2. `outcome` accepts exactly two spellings

Only `"success"` and `"failure"` pass. `"Success"`, `"FAILED"`, and `"denied"` are rejected.

Providers each have their own vocabulary for this. Normalising it is the adapter's job, at the
edge, once — not the rules engine's job, everywhere, forever. Restricting the value here is
what lets every downstream comparison against `"failure"` be written without a defensive check
around it.

`event_type` is deliberately *not* restricted in the same way. We know the complete set of
outcomes; we do not yet know the complete set of event types, and guessing one now would mean
rejecting legitimate events later.

### 3. `occurred_at` must carry a timezone, and is stored as UTC

A naive timestamp is rejected. One with an offset is converted to UTC before storage.

`2026-08-06T14:30:00` could be London or Tokyo — eight hours apart. Milestone 2's rules are
time-windowed ("five failed logins in ten minutes"), so an assumed timezone is an eight-hour
error injected directly into detection logic. Refusing to guess pushes the problem back to the
adapter, which is the only component that actually knows what the provider meant. Converting
everything to UTC on the way in means two events from different regions are directly
comparable without any component needing to think about offsets.

### 4. A validated event is immutable

Assigning to a field after creation raises an error.

An ingested event is a record of something that already happened at a provider. Nothing
downstream has a legitimate reason to revise it, and an accidental in-place edit — a rule
"normalising" a value, say — would be invisible and almost untraceable. This also matches the
project guardrail that predictions are immutable and analyst feedback is stored separately.

### Also decided, of lesser consequence

Required text fields reject the empty string. An empty string is a missing value in disguise:
it satisfies a plain "is this text?" check while carrying no information, so `user_id: ""`
would otherwise flow into the rules engine as a real user.

## Consequences

**Positive**

- Adapter defects surface at ingestion, in tests, naming the field at fault — rather than as
  degraded detection quality noticed weeks later, if at all.
- Downstream components can treat validated events as trustworthy and skip defensive checks.
- The rules in ADR 0001's table are now enforced by running code rather than stated in prose.

**Negative — accepted limitations**

- **Ingestion is brittle to upstream change.** If a provider adds a field and an adapter
  forwards it, ingestion for that provider stops until the adapter is updated. We are choosing
  a visible outage over invisible data loss, on the grounds that a security tool that is
  quietly wrong is worse than one that is loudly down. Revisit if real providers turn out to
  change payloads often (Milestone 6).
- **More work lands in the adapters.** Every provider adapter must normalise outcome
  vocabulary and supply timezone-aware timestamps. This is the correct place for it, but it is
  not free, and it will be felt each time a provider is added.
- **Local wall-clock time is not stored.** Converting to UTC keeps the *instant* but not what
  the clock said where the user was. A plausible future rule — "flag a login at 3am local
  time", since an unusual hour for that user is genuine signal — cannot read it as a field.

  It is derivable rather than lost: `occurred_at` plus `country` reconstructs it, so 14:20 UTC
  with `country: "JP"` is 23:20 local. Deliberately not stored as its own field, because a
  derived value kept alongside its inputs is a second thing that can disagree with the first —
  correct a country-to-offset mistake later and every stored local time is silently stale.
  Compute it where a rule needs it instead.

  The reconstruction inherits every weakness of `country`: it is optional, it is trusted as
  given (ADR 0001), and it is a coarse proxy for an offset — exact for `GB` or `JP`, ambiguous
  for `US` (six zones) or `RU` (eleven). Daylight saving means the mapping also depends on the
  date, not just the place. Revisit at Milestone 2 if a time-of-day rule is actually built.

- **Rejected events are currently dropped, not quarantined.** There is no dead-letter store —
  nowhere that a malformed event is kept for inspection. Combined with ADR 0001's decision not
  to retain the raw payload, a rejected event leaves only an error message behind. This needs
  addressing before any real provider feed is connected.

## Notes

Enforced by `src/sentinel_rank/domain/events.py`, with the contract spelled out test by test in
`tests/unit/test_authentication_event_schema.py` — the test names are readable as the list of
promises this schema makes.
