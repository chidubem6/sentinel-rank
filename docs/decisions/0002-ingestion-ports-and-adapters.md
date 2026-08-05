# 0002 — Ingestion Ports and Adapters

**Status:** Accepted
**Date:** 2026-08-05
**Builds on:** [0001 — Canonical Event Schema](0001-canonical-event-schema.md)

## Terms used in this document

- **Interface** — a list of operations something promises to provide, with no code behind them
  yet. A contract: "whatever you are, you must offer a `normalise` operation."
- **Implementation** — actual working code that fulfils an interface.
- **Port** — an interface owned by our application, written in our vocabulary, describing
  something we need from the outside world. Contains no knowledge of any specific outside system.
- **Adapter** — an implementation of a port for one specific outside system. All knowledge of
  that system's quirks lives here and nowhere else.
- **Application core** — our own logic: rules, features, scoring. The part that is genuinely
  ours rather than glue to somebody else's system.

## Context

ADR 0001 defined a canonical event schema — the shape every event takes once inside the system.
It settled *what the data looks like*. It did not settle *who is obliged to produce it, or how
that producer is invoked*.

Identity providers (Microsoft Entra ID, Okta, GitHub audit logs) each emit authentication
events in a different JSON shape. Without a defined boundary, provider-specific handling leaks
into the rules engine, feature calculation, and storage — every component acquiring a branch
per provider.

## Decision

Define a **port** for event ingestion, and one **adapter** per provider.

The port lives in `ingestion/base.py` and declares a single operation:

```python
class EventSource(ABC):
    @abstractmethod
    def normalise(self, raw: dict) -> AuthenticationEvent:
        """Translate one provider-native payload into a canonical event."""
```

Each provider gets its own file implementing that port — `ingestion/generic_json.py`,
`ingestion/entra_id.py`, and so on. The application core depends only on `EventSource`.
It never imports a specific adapter.

The direction of dependency is the point: **the outside world depends on our application,
not the reverse.**

### Constraint: one method only

The port declares `normalise` and nothing else. No `fetch`, `authenticate`, or `paginate`
until an adapter that genuinely needs them is being written.

An interface designed around a single implementation usually fits the second one badly.
This one is justified now because the second and third implementations are named, committed
scope, and their real payloads are known to differ only in field mapping. That evidence does
not extend to methods nobody needs yet.

## How events arrive: push versus pull

Two ways an event can reach us, with different consequences for the port.

**Push** — the provider sends events to us. Something outside calls into our application. Our
HTTP endpoint receives a payload and hands it to an adapter for translation. `normalise` is
sufficient.

**Pull** — we go and fetch events from the provider on a schedule. Our application calls out.
This needs more than translation: knowing where we got to last time, requesting the next batch,
respecting the provider's rate limits.

The industry terms for this direction are **driving** (something calls into us — the HTTP API)
and **driven** (we call out — the database, a provider API we poll).

Most identity providers are pull in practice. So a second port is expected eventually:

```python
class EventFetcher(ABC):
    @abstractmethod
    def fetch(self, since: datetime) -> list[AuthenticationEvent]: ...
```

That port is deliberately **not** being defined now. It is recorded here so the eventual need
is anticipated rather than discovered.

## Consequences

**Positive**

- Adding a provider means writing one adapter file. No other file changes.
- The rules engine, feature calculation, and scoring never learn that Okta or Entra exist.
- The core can be tested against a fake in-memory adapter — no database, no network, no Docker.
  Tests run in milliseconds and do not fail intermittently.
- A provider changing its log format affects exactly one file.

**Negative — accepted costs**

- One extra layer of indirection. Tracing an event's path means reading the port, then finding
  the adapter, rather than reading one function top to bottom.
- The abstraction is currently unproven. Only one adapter (generic JSON) will exist for some
  time, and a single implementation cannot demonstrate that the interface is right. The first
  real provider adapter is the test of this decision.
- The port assumes one raw payload maps to exactly one canonical event. A provider that batches
  several events into one payload, or splits one logical event across several records, would
  not fit and would force a revision.

## Notes

This pattern is known as **Ports and Adapters**, or **Hexagonal Architecture** (Alistair
Cockburn, 2005). The related idea of stopping an external system's vocabulary from leaking
into your own is called an **anti-corruption layer**.
