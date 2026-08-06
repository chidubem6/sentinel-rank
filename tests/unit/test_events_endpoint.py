"""What POST /api/v1/events promises to do.

These tests never start a real server or open a network socket. TestClient calls
the application in-process, which is why the whole file runs in milliseconds and
cannot fail because a port was busy.
"""

import pytest
from fastapi.testclient import TestClient

from sentinel_rank.api.app import app

client = TestClient(app)

ENDPOINT = "/api/v1/events"

VALID_EVENT = {
    "event_id": "evt-0001",
    "source": "entra_id",
    "occurred_at": "2026-08-06T14:30:00Z",
    "user_id": "user-alice",
    "event_type": "authentication_attempt",
    "outcome": "failure",
    "source_ip": "203.0.113.10",
    "country": "GB",
    "device_id": "device-7",
    "is_privileged": True,
}


def an_event_with(**overrides: object) -> dict:
    """Return the valid event with some fields replaced or added."""
    return {**VALID_EVENT, **overrides}


# --- Accepting a good event -------------------------------------------------


def test_accepts_a_valid_event_and_reports_it_as_created() -> None:
    response = client.post(ENDPOINT, json=VALID_EVENT)

    assert response.status_code == 201


def test_echoes_the_event_back_so_the_caller_can_see_what_we_understood() -> None:
    response = client.post(ENDPOINT, json=VALID_EVENT)

    body = response.json()
    assert body["event_id"] == "evt-0001"
    assert body["user_id"] == "user-alice"
    assert body["outcome"] == "failure"
    assert body["is_privileged"] is True


def test_returns_the_timestamp_converted_to_utc_not_as_it_was_sent() -> None:
    """The caller sends Berlin time and gets UTC back, which is how an adapter
    author discovers we are storing something different from what they sent."""
    response = client.post(
        ENDPOINT, json=an_event_with(occurred_at="2026-08-06T16:30:00+02:00")
    )

    assert response.status_code == 201
    assert response.json()["occurred_at"] == "2026-08-06T14:30:00Z"


def test_optional_fields_come_back_as_null_when_they_were_not_supplied() -> None:
    without_optional_fields = {
        key: value
        for key, value in VALID_EVENT.items()
        if key not in ("country", "device_id")
    }

    response = client.post(ENDPOINT, json=without_optional_fields)

    assert response.status_code == 201
    assert response.json()["country"] is None
    assert response.json()["device_id"] is None


# --- Rejecting a bad event --------------------------------------------------
#
# 422 Unprocessable Entity is FastAPI's status for "the JSON parsed fine, but it
# does not satisfy the schema". None of these rejections are coded by us — they
# are AuthenticationEvent's rules, enforced one layer earlier.


@pytest.mark.parametrize(
    "missing_field",
    [
        "event_id",
        "source",
        "occurred_at",
        "user_id",
        "event_type",
        "outcome",
        "source_ip",
        "is_privileged",
    ],
)
def test_rejects_an_event_missing_any_required_field(missing_field: str) -> None:
    incomplete = {k: v for k, v in VALID_EVENT.items() if k != missing_field}

    response = client.post(ENDPOINT, json=incomplete)

    assert response.status_code == 422
    assert missing_field in response.text


def test_rejects_an_event_carrying_a_field_we_do_not_recognise() -> None:
    response = client.post(ENDPOINT, json=an_event_with(sourceIp="203.0.113.10"))

    assert response.status_code == 422
    assert "sourceIp" in response.text


def test_rejects_an_outcome_that_is_not_success_or_failure() -> None:
    response = client.post(ENDPOINT, json=an_event_with(outcome="denied"))

    assert response.status_code == 422


def test_rejects_a_timestamp_with_no_timezone_and_says_why() -> None:
    response = client.post(
        ENDPOINT, json=an_event_with(occurred_at="2026-08-06T14:30:00")
    )

    assert response.status_code == 422
    assert "timezone" in response.text


def test_rejects_a_body_that_is_not_json_at_all() -> None:
    response = client.post(
        ENDPOINT,
        content="this is not json",
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 422


def test_names_the_offending_field_so_an_adapter_author_can_find_it() -> None:
    """A rejection that does not say what was wrong costs someone an afternoon."""
    response = client.post(ENDPOINT, json=an_event_with(outcome="denied"))

    assert "outcome" in response.text


# --- The endpoint itself ----------------------------------------------------


def test_does_not_answer_get_requests_on_the_ingestion_path() -> None:
    """405 Method Not Allowed. Retrieval is a different endpoint, built later."""
    response = client.get(ENDPOINT)

    assert response.status_code == 405


def test_unknown_paths_are_not_found() -> None:
    response = client.post("/api/v1/nonsense", json=VALID_EVENT)

    assert response.status_code == 404
