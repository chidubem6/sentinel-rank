"""The HTTP API — SentinelRank's front door.

This module wires the canonical event schema to an HTTP endpoint. It contains no
security logic and no storage: its only job is to accept a request, hand the body
to `AuthenticationEvent` for validation, and turn the result into a response.

See ADR 0007 for the API contract and what it deliberately does not do yet.
"""

from fastapi import FastAPI, status

from sentinel_rank.domain.events import AuthenticationEvent

# The application object. Everything else in this file attaches to it, and the
# server (uvicorn) is pointed at it to start serving:
#
#   .venv\Scripts\uvicorn sentinel_rank.api.app:app --reload
#
# The title and version appear in the automatically generated documentation that
# FastAPI serves at /docs — one of the few things here we get without writing it.
app = FastAPI(
    title="SentinelRank",
    version="0.1.0",
    summary="Explainable identity-security alert prioritisation",
)


@app.post(
    "/api/v1/events",
    status_code=status.HTTP_201_CREATED,
    response_model=AuthenticationEvent,
    summary="Ingest one authentication event",
    tags=["events"],
)
def ingest_event(event: AuthenticationEvent) -> AuthenticationEvent:
    """Accept one canonical authentication event.

    The type annotation on `event` is doing nearly all of the work in this
    function. Because it names a Pydantic model, FastAPI reads the request body
    as JSON and validates it against `AuthenticationEvent` before this function
    is entered. A malformed event never reaches this code — the caller gets a
    422 response describing exactly which field was wrong, and none of that
    error handling is written by us.

    So by the time we are inside the function body, `event` is guaranteed valid.

    NOT YET PERSISTED. This slice deliberately stops at validation, so that HTTP
    and FastAPI are the only new things introduced. The event is echoed back and
    then discarded. That makes the 201 status code aspirational rather than
    accurate for now — nothing is created — and it is the contract we are
    committing to, not a description of today's behaviour. Storage lands in the
    next slice. See ADR 0007.
    """
    return event
