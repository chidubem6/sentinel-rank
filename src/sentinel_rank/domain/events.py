"""The canonical authentication event.

This is ADR 0001 expressed as code. Every identity provider we ever support
(Microsoft Entra ID, Okta, GitHub) emits a different JSON shape; provider-specific
adapters translate those shapes into this one at the edge of the system. Nothing
downstream — rules, features, scoring, storage — ever sees a provider's own format.

That makes this class the boundary guard. Data that gets past it is trusted by
everything else, so it is deliberately strict about what it lets through.
"""

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AuthenticationEvent(BaseModel):
    """One authentication attempt, normalised into SentinelRank's own vocabulary."""

    model_config = ConfigDict(
        # Reject any field not listed below. A provider payload has dozens of fields
        # and an adapter maps ten; if an eleventh arrives, the adapter has a bug and
        # we want to hear about it now rather than lose detection quietly.
        extra="forbid",
        # An ingested event is a record of something that already happened. Nothing
        # downstream has any business editing it, so assignment after creation raises.
        frozen=True,
    )

    # --- Identity and origin -------------------------------------------------
    # min_length=1 throughout: an empty string is a missing value wearing a disguise,
    # and it would pass a plain `str` check unnoticed.
    event_id: str = Field(min_length=1)
    """Stable unique identifier from the source system. Our idempotency key: seeing
    the same event_id twice must not create a second stored event."""

    source: str = Field(min_length=1)
    """Which adapter produced this event, e.g. "entra_id"."""

    occurred_at: datetime
    """When the event happened at the provider — NOT when it reached us. The gap
    between the two is what makes late and out-of-order events possible."""

    # --- Subject and action --------------------------------------------------
    user_id: str = Field(min_length=1)
    """Subject of the authentication attempt."""

    event_type: str = Field(min_length=1)
    """Kind of event, e.g. "authentication_attempt". Left as a free string for now:
    unlike outcome, we do not yet know the full set of values we will need."""

    outcome: Literal["success", "failure"]
    """Result of the attempt. Restricted to exactly these two spellings so that
    downstream rules can compare against them without defensive checks. Normalising
    "Success" or "FAILED" is the adapter's job, per ADR 0002."""

    # --- Context -------------------------------------------------------------
    source_ip: str = Field(min_length=1)
    """Origin address. Keys the IP-based features in Milestone 2."""

    country: str | None = None
    """Location as reported by the provider. Optional — not every event carries it.
    Trusted as given; see the accepted limitation in ADR 0001."""

    device_id: str | None = None
    """Device identifier, where the provider supplies one. Supports new-device
    detection."""

    is_privileged: bool
    """Whether the account holds elevated privileges."""

    @field_validator("occurred_at")
    @classmethod
    def timestamp_must_carry_a_timezone_and_is_stored_as_utc(
        cls, value: datetime
    ) -> datetime:
        """Reject ambiguous timestamps, and put the rest on a common clock.

        "2026-08-06T14:30:00" names no timezone, so it could be London or Tokyo —
        an eight-hour difference. Every time-windowed rule in Milestone 2 ("five
        failures in ten minutes") is wrong by that amount if we guess. So we refuse
        to guess, and convert anything that does carry an offset to UTC, meaning
        two events from different regions are directly comparable.
        """
        if value.tzinfo is None:
            raise ValueError(
                "occurred_at must include a timezone offset "
                "(e.g. '2026-08-06T14:30:00Z' or '2026-08-06T16:30:00+02:00'); "
                "a timestamp with no timezone is ambiguous"
            )
        return value.astimezone(UTC)
