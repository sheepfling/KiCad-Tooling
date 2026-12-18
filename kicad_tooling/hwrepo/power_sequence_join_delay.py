"""Reviewed propagation from all-ready inputs to final enable."""

from pydantic import model_validator

from .model_primitives import NonEmptyText, StrictModel
from .power_sequence_timing_models import Milliseconds


class PowerSequenceJoinDelay(StrictModel):
    """Bounds for a reviewed join's additional control propagation."""

    minimum_ms: Milliseconds
    maximum_ms: Milliseconds
    basis: NonEmptyText

    @model_validator(mode="after")
    def ordered(self) -> "PowerSequenceJoinDelay":
        if self.minimum_ms > self.maximum_ms:
            raise ValueError("Join propagation bounds must be ordered")
        return self
