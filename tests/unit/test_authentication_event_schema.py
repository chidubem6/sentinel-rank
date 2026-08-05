"""What the canonical event schema promises to do.

Read the test names top to bottom and you have the contract: what this class
accepts, what it refuses, and what it guarantees to everything downstream.
"""

from datetime import UTC, datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from sentinel_rank.domain.events import AuthenticationEvent

# A complete, valid event. Individual tests copy this and change one thing, so that
# when a test fails you know the failure is about the one field it touched.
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


# --- The happy path ---------------------------------------------------------


def test_accepts_a_complete_well_formed_event() -> None:
    event = AuthenticationEvent(**VALID_EVENT)

    assert event.event_id == "evt-0001"
    assert event.outcome == "failure"
    assert event.is_privileged is True


def test_country_and_device_id_are_optional_and_default_to_none() -> None:
    without_optional_fields = {
        key: value
        for key, value in VALID_EVENT.items()
        if key not in ("country", "device_id")
    }

    event = AuthenticationEvent(**without_optional_fields)

    assert event.country is None
    assert event.device_id is None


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

    with pytest.raises(ValidationError) as caught:
        AuthenticationEvent(**incomplete)

    assert missing_field in str(caught.value)


# --- Unknown fields: adapter bugs must be loud ------------------------------


def test_rejects_an_event_carrying_a_field_we_do_not_recognise() -> None:
    """An adapter that maps a field we never agreed on has a bug. Say so."""
    with pytest.raises(ValidationError) as caught:
        AuthenticationEvent(**an_event_with(sourceIp="203.0.113.10"))

    assert "sourceIp" in str(caught.value)


# --- Outcome is a closed set ------------------------------------------------


@pytest.mark.parametrize("valid_outcome", ["success", "failure"])
def test_accepts_the_two_agreed_outcome_values(valid_outcome: str) -> None:
    event = AuthenticationEvent(**an_event_with(outcome=valid_outcome))

    assert event.outcome == valid_outcome


@pytest.mark.parametrize("wrong_outcome", ["Success", "FAILURE", "failed", "denied", ""])
def test_rejects_any_outcome_spelling_other_than_success_or_failure(
    wrong_outcome: str,
) -> None:
    """Normalising provider vocabulary is the adapter's job, not the rules engine's."""
    with pytest.raises(ValidationError):
        AuthenticationEvent(**an_event_with(outcome=wrong_outcome))


# --- Timestamps must be unambiguous -----------------------------------------


def test_rejects_a_timestamp_with_no_timezone() -> None:
    """Without an offset the instant is unknowable, and every time window is wrong."""
    with pytest.raises(ValidationError) as caught:
        AuthenticationEvent(**an_event_with(occurred_at="2026-08-06T14:30:00"))

    assert "timezone" in str(caught.value)


def test_converts_a_timestamp_with_an_offset_into_utc() -> None:
    """16:30 in Berlin (+02:00) and 14:30 in London are the same instant, and are
    stored identically, so events from different regions compare directly."""
    event = AuthenticationEvent(**an_event_with(occurred_at="2026-08-06T16:30:00+02:00"))

    assert event.occurred_at == datetime(2026, 8, 6, 14, 30, tzinfo=UTC)
    assert event.occurred_at.utcoffset() == timedelta(0)


def test_accepts_an_already_aware_datetime_object_unchanged() -> None:
    """Adapters will hand us real datetime objects, not just strings."""
    berlin = timezone(timedelta(hours=2))
    event = AuthenticationEvent(
        **an_event_with(occurred_at=datetime(2026, 8, 6, 16, 30, tzinfo=berlin))
    )

    assert event.occurred_at == datetime(2026, 8, 6, 14, 30, tzinfo=UTC)


# --- Empty strings are missing values in disguise ---------------------------


@pytest.mark.parametrize(
    "required_string_field",
    ["event_id", "source", "user_id", "event_type", "source_ip"],
)
def test_rejects_an_empty_string_in_any_required_text_field(
    required_string_field: str,
) -> None:
    with pytest.raises(ValidationError) as caught:
        AuthenticationEvent(**an_event_with(**{required_string_field: ""}))

    assert required_string_field in str(caught.value)


# --- Immutability -----------------------------------------------------------


def test_refuses_to_let_a_stored_event_be_edited_after_creation() -> None:
    """An event is a record of something that happened. It does not get revised."""
    event = AuthenticationEvent(**VALID_EVENT)

    with pytest.raises(ValidationError):
        event.outcome = "success"
