"""Screen startup pulse trains against an independently reviewed burst rating."""

from .electrical_report_models import ElectricalCheck
from .fuse_startup_models import FuseStartupPulse
from .rating_utilization import exact_measure, finite_fraction_display


def startup_burst_checks(
    pulse: FuseStartupPulse, base: str, applicable: bool
) -> tuple[ElectricalCheck, ...]:
    burst = pulse.burst
    if burst is None:
        return ()
    ids = (f"{base}/fuse-startup-burst-scope", f"{base}/fuse-startup-burst-energy")
    if not applicable:
        return tuple(
            ElectricalCheck(id=id_, status="NOT_APPLICABLE", detail="Native fuse identity differs.")
            for id_ in ids
        )
    scope = (
        burst.maximum_pulse_count <= burst.rated_maximum_pulse_count
        and burst.maximum_burst_duration_s <= burst.rated_maximum_burst_duration_s
        and burst.minimum_start_period_s >= burst.rated_minimum_start_period_s
        and pulse.maximum_pulse_duration_s <= burst.minimum_start_period_s
        and pulse.maximum_pulse_duration_s <= burst.maximum_burst_duration_s
        and pulse.maximum_pulse_duration_s <= pulse.rated_pulse_duration_s
    )
    energy = exact_measure(pulse.maximum_pulse_a2s) * burst.maximum_pulse_count
    display = finite_fraction_display(energy)
    return (
        ElectricalCheck(
            id=ids[0],
            status="PASS" if scope else "FAIL",
            detail=(
                f"Burst of at most {burst.maximum_pulse_count} pulses over "
                f"{burst.maximum_burst_duration_s:g} s with start period at least "
                f"{burst.minimum_start_period_s:g} s must fit the reviewed count, duration "
                f"and period scope without overlapping pulses. "
                f"Conditions: {burst.matching_conditions_basis}. Rating: {burst.rating_basis}."
            ),
        ),
        ElectricalCheck(
            id=ids[1],
            status=(
                "PASS" if energy < exact_measure(burst.minimum_burst_pre_arcing_a2s) else "FAIL"
            )
            if scope
            else "NOT_APPLICABLE",
            detail=(
                f"Burst energy bound ({burst.maximum_pulse_count} × "
                f"{pulse.maximum_pulse_a2s:g} A²s) must be below reviewed "
                f"{burst.minimum_burst_pre_arcing_a2s:g} A²s. Stress: {burst.stress_basis}."
                if scope
                else "The pulse train exceeds the reviewed burst scope."
            ),
            observed=display if scope else None,
            unit="A²s" if scope and display is not None else None,
        ),
    )
