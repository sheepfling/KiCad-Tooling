"""Compare a reviewed rectangular voltage transient within its rated scope."""

from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck


def voltage_transient_checks(
    requirement: ComponentVoltageRatingRequirement, base: str, evidence_matches: bool
) -> tuple[ElectricalCheck, ...]:
    """Require duration and repetition applicability before comparing voltage."""
    transient = requirement.voltage_transient
    if transient is None:
        return ()
    kinds = ("duration", "voltage") + (
        ("repetition",) if transient.repetition_period_s is not None else ()
    )
    if not evidence_matches:
        return tuple(
            ElectricalCheck(
                id=f"{base}/transient-{kind}",
                status="NOT_APPLICABLE",
                detail="Transient was not compared because native identity or pin evidence differs.",
            )
            for kind in kinds
        )
    duration_ok = transient.duration_s <= transient.rated_duration_s
    checks = [
        ElectricalCheck(
            id=f"{base}/transient-duration",
            status="PASS" if duration_ok else "FAIL",
            detail=f"Duration {transient.duration_s:g} s versus rated {transient.rated_duration_s:g} s. Basis: {transient.rating_basis}.",
        )
    ]
    repetition_ok = True
    if (
        transient.repetition_period_s is not None
        and transient.rated_minimum_repetition_period_s is not None
    ):
        repetition_ok = transient.repetition_period_s >= transient.rated_minimum_repetition_period_s
        checks.append(
            ElectricalCheck(
                id=f"{base}/transient-repetition",
                status="PASS" if repetition_ok else "FAIL",
                detail=(
                    f"Period {transient.repetition_period_s:g} s versus minimum rated "
                    f"{transient.rated_minimum_repetition_period_s:g} s. Basis: {transient.repetition_basis}."
                ),
            )
        )
    applicable = duration_ok and repetition_ok
    checks.append(
        ElectricalCheck(
            id=f"{base}/transient-voltage",
            status=(
                "PASS" if transient.maximum_voltage_v <= transient.allowable_voltage_v else "FAIL"
            )
            if applicable
            else "NOT_APPLICABLE",
            detail=(
                f"Transient {transient.maximum_voltage_v:g} V versus {transient.allowable_voltage_v:g} V allowance. "
                f"Stress basis: {transient.stress_basis}. Rating basis: {transient.rating_basis}."
                if applicable
                else "Transient voltage is outside the reviewed duration or repetition scope."
            ),
            observed=transient.maximum_voltage_v if applicable else None,
            unit="V" if applicable else None,
        )
    )
    return tuple(checks)
