"""Compare startup pulses against reviewed minimum fuse pre-arcing energy."""

from .component_rating_models import ComponentPowerRatingRequirement
from .electrical_report_models import ElectricalCheck
from .fuse_startup_envelope import startup_envelope_check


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
    if not evidence_matches:
        return tuple(
            ElectricalCheck(
                id=f"{base}/{name}",
                status="NOT_APPLICABLE",
                detail="Fuse startup was not compared because native identity or pins differ.",
            )
            for name in names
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
    return checks + ((envelope,) if envelope is not None else ())
