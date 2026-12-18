"""Reconcile capacitor voltage stress with reviewed RC envelopes."""

from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck


def rc_voltage_envelope_checks(
    requirement: ComponentVoltageRatingRequirement, base: str, evidence_matches: bool
) -> tuple[ElectricalCheck, ...]:
    """Check that the declared forward voltage stress covers RC voltage bounds."""
    bounds: list[tuple[str, float]] = []
    charge = requirement.rc_charge
    if charge is not None:
        bounds.append(
            (
                "rc-charge-voltage-envelope",
                max(charge.maximum_source_voltage_v, charge.maximum_initial_voltage_v or 0),
            )
        )
    discharge = requirement.discharge_time
    if discharge is not None:
        bounds.append(("discharge-voltage-envelope", discharge.maximum_initial_voltage_v))
    return tuple(
        ElectricalCheck(
            id=f"{base}/{name}",
            status=("PASS" if voltage <= requirement.maximum_expected_voltage_v else "FAIL")
            if evidence_matches
            else "NOT_APPLICABLE",
            detail=(
                f"RC voltage bound {voltage:g} V must fit declared forward stress "
                f"{requirement.maximum_expected_voltage_v:g} V."
                if evidence_matches
                else "Native capacitor or RC path evidence differs."
            ),
            observed=voltage if evidence_matches else None,
            unit="V" if evidence_matches else None,
        )
        for name, voltage in bounds
    )
