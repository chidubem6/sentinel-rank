# 0001 — Canonical Event Schema

**Status:** Accepted
**Date:** 2026-08-05

## Context

SentinelRank must eventually ingest authentication events from multiple identity providers
(Microsoft Entra ID, Okta, GitHub audit logs). Each provider emits a different JSON shape,
with different field names, nesting, and conventions for expressing success or failure.

If provider-specific shapes reach the rules engine, feature calculation, or storage, then
every one of those components needs branching logic per provider. Adding a fourth provider
would mean editing dozens of files, and a mapping mistake would silently disable detection
for that provider alone.

## Decision

Define one canonical authentication event schema. Provider-specific adapters translate raw
events into it at the system edge; every component downstream is provider-blind.

The first version carries ten fields:

| Field | Type | Required | Purpose |
| --- | --- | --- | --- |
| `event_id` | string | yes | Stable unique identifier; the idempotency key |
| `source` | string | yes | Which adapter produced this event |
| `occurred_at` | timestamp (UTC) | yes | When the event happened, not when it arrived |
| `user_id` | string | yes | Subject of the authentication attempt |
| `event_type` | string | yes | Kind of event, e.g. `authentication_attempt` |
| `outcome` | `success` \| `failure` | yes | Result of the attempt |
| `source_ip` | string | yes | Origin address; keys the IP-based features |
| `country` | string | no | Derived location; supports new-country detection |
| `device_id` | string | no | Device identifier; supports new-device detection |
| `is_privileged` | boolean | yes | Whether the account holds elevated privileges |

Rejected alternatives:

- **Six core fields** — faster to build, but omits `country`, `device_id`, and `event_type`,
  each of which is required by a Milestone 2 rule. Would force a schema migration almost
  immediately.
- **Twelve fields, adding `failure_reason` and `raw_event`** — preserves more signal, at the
  cost of more mapping work in every adapter and significantly larger storage. Deferred until
  a real need is demonstrated.

## Consequences

**Positive**

- Adding an identity provider requires one new adapter and no changes downstream.
- Rules, features, scoring, and persistence stay independent of any vendor's data model.
- Every field earns its place against a named Milestone 2 rule or enrichment feature.

**Negative — accepted limitations**

- **Failure detail is lost.** Entra ID distinguishes a wrong password (error 50126) from a
  locked account and from a failed MFA challenge. All three collapse to `outcome: "failure"`.
  These are genuinely different security stories. Revisit when the first real provider adapter
  is built (Milestone 6).
- **The original payload is not retained.** A mapping bug cannot be diagnosed from stored data
  alone, because the input that produced it is gone.
- **`country` is trusted as given.** It is treated as an attribute of the event rather than
  derived and verified by this system, and can be trivially misrepresented via VPN or proxy.

## Notes

`occurred_at` is when the event happened at the provider, which is not when it reached us.
The gap between the two is what makes late and out-of-order events possible, and that affects
every time-windowed feature. See the open question in [README.md](../../README.md) on how late
events should affect scoring.
