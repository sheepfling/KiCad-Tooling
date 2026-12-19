"""Compare startup pulses against reviewed minimum fuse pre-arcing energy."""

from .component_rating_models import ComponentPowerRatingRequirement
from .electrical_report_models import ElectricalCheck
from .fuse_startup_burst import startup_burst_checks
from .fuse_startup_envelope import startup_envelope_check
from .fuse_startup_time import startup_time_checks
from .rating_utilization import exact_measure


def fuse_startup_checks(
    requirement: ComponentPowerRatingRequirement, base: str, evidence_matches: bool
) -> tuple[ElectricalCheck, ...]:
    rating = requirement.fuse_interrupting
    pulse = rating.startup if rating is not None else None
    if pulse is None:
        return ()
    names: tuple[str, ...] = ("fuse-startup-scope", "fuse-startup-pre-arcing")
    if pulse.current_envelope is not None:
        names += ("fuse-startup-envelope",)
    if pulse.recovery_scope is not None:
        names += ("fuse-startup-recovery",)
    if not evidence_matches:
        return (
            tuple(
                ElectricalCheck(
                    id=f"{base}/{name}",
                    status="NOT_APPLICABLE",
                    detail="Fuse startup was not compared because native identity or pins differ.",
                )
                for name in names
            )
            + startup_time_checks(pulse, base, False)
            + startup_burst_checks(pulse, base, False)
        )
    scope = pulse.maximum_pulse_duration_s <= pulse.rated_pulse_duration_s
    checks = (
        ElectricalCheck(
            id=f"{base}/{names[0]}",
            status="PASS" if scope else "FAIL",
            detail=(
                f"Pulse duration {pulse.maximum_pulse_duration_s:g} s versus reviewed "
                f"{pulse.rated_pulse_duration_s:g} s. Matching conditions: "
                f"{pulse.matching_conditions_basis}. Rating: {pulse.rating_basis}."
            ),
        ),
        ElectricalCheck(
            id=f"{base}/{names[1]}",
            status=("PASS" if pulse.maximum_pulse_a2s < pulse.minimum_pre_arcing_a2s else "FAIL")
            if scope
            else "NOT_APPLICABLE",
            detail=(
                f"Startup {pulse.maximum_pulse_a2s:g} A²s must be below minimum pre-arcing "
                f"{pulse.minimum_pre_arcing_a2s:g} A²s. Stress: {pulse.stress_basis}. "
                f"Rating: {pulse.rating_basis}."
            )
            if scope
            else "The startup pulse exceeds the reviewed duration scope.",
            observed=pulse.maximum_pulse_a2s if scope else None,
            unit="A²s" if scope else None,
        ),
    )
    envelope = startup_envelope_check(pulse, check_id=f"{base}/fuse-startup-envelope")
    recovery = pulse.recovery_scope
    recovery_checks: tuple[ElectricalCheck, ...] = ()
    if recovery is not None:
        available = exact_measure(recovery.minimum_operating_period_s) - exact_measure(
            pulse.maximum_pulse_duration_s
        )
        recovery_checks = (
            ElectricalCheck(
                id=f"{base}/fuse-startup-recovery",
                status=(
                    "PASS"
                    if available >= exact_measure(recovery.rated_minimum_recovery_period_s)
                    else "FAIL"
                ),
                detail=(
                    f"Start-to-start period {recovery.minimum_operating_period_s:g} s minus "
                    f"pulse duration {pulse.maximum_pulse_duration_s:g} s must cover reviewed "
                    f"off-time {recovery.rated_minimum_recovery_period_s:g} s. Basis: {recovery.basis}."
                ),
            ),
        )
    return (
        checks
        + ((envelope,) if envelope is not None else ())
        + recovery_checks
        + startup_time_checks(pulse, base, True)
        + startup_burst_checks(pulse, base, True)
    )
