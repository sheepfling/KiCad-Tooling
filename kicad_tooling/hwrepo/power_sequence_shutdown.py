"""Reviewed shutdown ordering for mapped power-sequence dependencies."""

from fractions import Fraction

from pydantic import Field, model_validator

from .model_primitives import NonEmptyText, StrictModel
from .power_sequence_timing_models import Milliseconds


class PowerShutdownTiming(StrictModel):
    """Bounds relative to one explicitly reviewed common shutdown event."""

    predecessor_invalid_earliest_ms: Milliseconds
    successor_safe_latest_ms: Milliseconds
    required_separation_ms: Milliseconds
    basis: NonEmptyText

    predecessor_invalid_latest_ms: Milliseconds | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    predecessor_invalid_deadline_ms: Milliseconds | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def ordered_bounds(self) -> "PowerShutdownTiming":
        if (self.predecessor_invalid_latest_ms is None) != (
            self.predecessor_invalid_deadline_ms is None
        ):
            raise ValueError("Shutdown deadline requires the latest predecessor invalid time")
        if (
            self.predecessor_invalid_latest_ms is not None
            and self.predecessor_invalid_latest_ms < self.predecessor_invalid_earliest_ms
        ):
            raise ValueError("Latest predecessor invalid time must follow the earliest time")
        return self


def power_shutdown_issues(dependency_id: str, timing: PowerShutdownTiming) -> tuple[str, ...]:
    """Require the successor to become safe before the predecessor becomes invalid."""
    required = Fraction(str(timing.successor_safe_latest_ms)) + Fraction(
        str(timing.required_separation_ms)
    )
    available = Fraction(str(timing.predecessor_invalid_earliest_ms))
    issues: list[str] = []
    if available < required:
        issues.append(
            f"{dependency_id}: earliest predecessor invalid time ({available} ms) precedes "
            f"required successor-safe separation ({required} ms); basis: {timing.basis}"
        )
    if (
        timing.predecessor_invalid_latest_ms is not None
        and timing.predecessor_invalid_deadline_ms is not None
        and timing.predecessor_invalid_latest_ms > timing.predecessor_invalid_deadline_ms
    ):
        issues.append(
            f"{dependency_id}: latest predecessor invalid time "
            f"({timing.predecessor_invalid_latest_ms:g} ms) exceeds shutdown deadline "
            f"({timing.predecessor_invalid_deadline_ms:g} ms); basis: {timing.basis}"
        )
    return tuple(issues)
