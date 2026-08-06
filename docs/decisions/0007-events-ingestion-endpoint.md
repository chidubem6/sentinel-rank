# 0007 — Events Ingestion Endpoint

**Status:** Accepted
**Date:** 2026-08-06
**Builds on:** [0001 — Canonical Event Schema](0001-canonical-event-schema.md),
[0002 — Ingestion Ports and Adapters](0002-ingestion-ports-and-adapters.md)

## Context

ADR 0001 defined what an event looks like and ADR 0005 defined how strictly it is checked, but
there is still no way to get an event into the system. Everything so far is a class that only
tests call.

`POST /api/v1/events` is the first way in. Being an HTTP interface, its shape is harder to
change than internal code: once anything calls it, changing the response or the status codes
breaks that caller. The contract is worth deciding deliberately rather than discovering.

Terms, defined once:

- **Endpoint** — one URL that accepts requests, paired with the method it responds to.
- **HTTP method** — the verb on a request. `POST` means "here is a new thing"; `GET` means
  "give me something".
- **Status code** — the three-digit number in a response saying what happened. `2xx` worked,
  `4xx` the caller was wrong, `5xx` we were wrong.
- **Request body** — the data sent with a request. Here, JSON describing one event.

## Decision

One endpoint: `POST /api/v1/events`, accepting a single canonical event as a JSON body,
validating it against `AuthenticationEvent`, and returning `201 Created` with the validated
event.

### Versioned path from the start

`/api/v1/` rather than `/events`. If the event shape ever has to change incompatibly, `v2` can
be added and both served while callers migrate. Retrofitting a version prefix means breaking
every caller at once, on a date we do not choose.

### One event per request, not a list

The simplest contract that can work: one event in, one result out. Either it was accepted or it
was rejected, and there is no third case to design for.

A list was the alternative, and it matches how providers actually deliver data — Entra ID
returns pages of events. It was rejected for now because it forces an unavoidable question
immediately: if event 47 of 100 is invalid, is the whole batch rejected, or are 99 stored and
one reported? Partial success is genuinely hard — it needs a response format that reports
per-event outcomes, and a caller sophisticated enough to act on it. Neither answer is obvious,
and nothing yet needs one.

A batch endpoint can be added later alongside this one without breaking it. The cost of
deferring is that a real provider adapter with 10,000 events makes 10,000 requests, which is
slow. That becomes a real problem at Milestone 6, not before.

### `201 Created`, returning the full event

`201` is the status for "a new thing now exists". Returning the whole event, rather than just
its identifier, exists to make our interpretation visible: `occurred_at` is converted to UTC
during validation, so a caller who sends `16:30:00+02:00` gets back `14:30:00Z`. That
difference is the fastest way for an adapter author to notice they are sending something other
than what they meant.

Rejected: `202 Accepted`, which means "received, will process later". Honest only if events
were queued rather than handled immediately, and they are not. Describing an architecture we
did not build would be a lie told in a status code.

### Validation errors return `422`, and we write none of it

A malformed event never reaches our function. FastAPI validates the body against
`AuthenticationEvent` first and answers with `422 Unprocessable Entity`, naming the field at
fault. Every rule from ADR 0005 — unknown fields, the closed `outcome` set, the timezone
requirement, empty strings — is enforced at the HTTP boundary without a line of error handling
in this project.

### This slice stops before storage

The endpoint validates and returns. Nothing is persisted; the event is discarded.

This keeps HTTP and FastAPI the only unfamiliar things introduced at once. The alternative —
endpoint and database together — would have introduced HTTP, FastAPI, SQLAlchemy, object-
relational mapping, and migrations simultaneously, with no way to tell which layer a failure
came from.

## Consequences

**Positive**

- There is a running system that accepts input, rather than a library only tests call.
- Every validation rule from ADR 0005 is now enforced at the system boundary for free.
- The contract is fixed before anything depends on it, which is the only cheap time to fix it.
- FastAPI generates interactive documentation at `/docs` from the schema, at no cost.

**Negative — accepted limitations**

- **`201 Created` is currently a lie.** Nothing is created; the event is validated and thrown
  away. The status describes the contract being committed to, not today's behaviour. This is
  resolved by the next slice and must not be left standing beyond it.
- **No idempotency.** `event_id` is documented as the idempotency key, but with no storage
  there is nothing to compare against, so sending the same event twice succeeds twice. What a
  duplicate should return — `409 Conflict` or a silently idempotent `201` — is deliberately
  undecided until persistence makes the question real.
- **No authentication.** Anyone who can reach the endpoint can inject events. For a system
  whose output is security alerts, forged input is a serious problem: an attacker able to post
  events could bury a real alert under noise. Acceptable only because nothing is deployed.
  Must be resolved before any real deployment, and is not in Milestone 1.
- **No rate limiting and no request size limit.** A single enormous body or a flood of requests
  has nothing standing in its way.
- **The generic-JSON adapter is not wired in yet.** The endpoint validates directly against
  `AuthenticationEvent` rather than calling an `EventSource` implementation as ADR 0002
  describes. For a payload that is already canonical these are the same operation, but the
  seam ADR 0002 designed is not exercised, and the first real provider adapter is what will
  prove it works.

## Notes

Implemented in `src/sentinel_rank/api/app.py`, with the contract stated test by test in
`tests/unit/test_events_endpoint.py`.

Tests use FastAPI's `TestClient`, which calls the application in-process rather than over a
network socket. No server is started and no port is opened, so the tests run in milliseconds
and cannot fail because something else was using the port.

The test dependency changed from `httpx` to `httpx2` in this slice: Starlette, which FastAPI is
built on, now emits a deprecation warning when `TestClient` is used with the older library.
Warnings that are always present train everyone to ignore warnings.
