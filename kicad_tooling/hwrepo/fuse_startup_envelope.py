"""Check reviewed startup current envelopes against declared fuse stress."""

from .electrical_report_models import ElectricalCheck
from .fuse_startup_models import FuseStartupPulse
from .rating_utilization import exact_measure, finite_fraction_display


def startup_envelope_check(pulse: FuseStartupPulse, *, check_id: str) -> ElectricalCheck | None:
    """Bound startup I²t by a rectangular current envelope."""
    envelope = pulse.current_envelope
    if envelope is None:
        return None
    bound = exact_measure(envelope.maximum_current_a) ** 2 * exact_measure(
        envelope.maximum_duration_s
    )
    display = finite_fraction_display(bound)
    text = f"{display:g} A²s" if display is not None else "outside report range"
    return ElectricalCheck(
        id=check_id,
        status=(
            "PASS"
            if bound <= exact_measure(pulse.maximum_pulse_a2s)
            and envelope.maximum_duration_s <= pulse.maximum_pulse_duration_s
            else "FAIL"
        ),
        detail=(
            f"Rectangular startup bound {text} over {envelope.maximum_duration_s:g} s "
            f"must fit declared {pulse.maximum_pulse_a2s:g} A²s and "
            f"{pulse.maximum_pulse_duration_s:g} s. Basis: {envelope.basis}."
        ),
        observed=display,
        unit="A²s",
    )
