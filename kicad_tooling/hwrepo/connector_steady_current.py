"""Conservative steady-state heating bounds for reviewed connector loads."""

from fractions import Fraction

from .connector_contact_pulse import ConnectorContactPulseLimit
from .connector_contact_repetition import (
    ConnectorContactRepetitionLimit,
    contact_train_mean_square,
)
from .rating_utilization import exact_measure


def connector_steady_mean_square(
    current_a: float,
    pulse: ConnectorContactPulseLimit | None,
    repetition: ConnectorContactRepetitionLimit | None,
) -> Fraction | None:
    """Return the larger DC or periodic heating bound when the train is in scope."""
    dc = exact_measure(current_a) ** 2
    if pulse is None or repetition is None:
        return dc
    if (
        pulse.maximum_pulse_duration_s > pulse.rated_pulse_duration_s
        or repetition.minimum_period_s < repetition.rated_minimum_period_s
        or pulse.maximum_pulse_duration_s > repetition.minimum_period_s
        or pulse.rated_pulse_duration_s > repetition.rated_minimum_period_s
    ):
        return None
    return max(dc, contact_train_mean_square(pulse, repetition))
