"""Reconcile capacitor voltage stress with reviewed RC envelopes."""

from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure, finite_fraction_display


def rc_voltage_envelope_checks(
    requirement: ComponentVoltageRatingRequirement,
    base: str,
    evidence_matches: bool,
    *,
    discharge_evidence_matches: bool | None = None,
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
    hold_up = requirement.hold_up_envelope
    if hold_up is not None:
        bounds.append(("hold-up-voltage-envelope", hold_up.minimum_initial_voltage_v))
    constant_power = requirement.constant_power_hold_up
    if constant_power is not None:
        bounds.append(("constant-power-voltage-envelope", constant_power.minimum_initial_voltage_v))
    checks = tuple(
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
    if discharge is None or discharge.injection is None:
        return checks
    injection = discharge.injection
    equilibrium = exact_measure(injection.maximum_current_a) * exact_measure(
        discharge.maximum_discharge_resistance_ohm
    )
    injection_evidence = evidence_matches and discharge_evidence_matches is not False
    return checks + (
        ElectricalCheck(
            id=f"{base}/discharge-injection-voltage-envelope",
            status=(
                "PASS"
                if equilibrium <= exact_measure(requirement.maximum_expected_voltage_v)
                else "FAIL"
            )
            if injection_evidence
            else "NOT_APPLICABLE",
            detail=(
                f"Persistent injection equilibrium Imax Rmax must fit the declared forward voltage. "
                f"Injection: {injection.basis}. Resistance: {discharge.resistance_basis}."
                if injection_evidence
                else "Native capacitor or discharge path evidence differs."
            ),
            observed=finite_fraction_display(equilibrium) if injection_evidence else None,
            unit="V" if injection_evidence else None,
        ),
    )


def ramp_voltage_envelope_check(
    requirement: ComponentVoltageRatingRequirement, base: str, evidence_matches: bool
) -> ElectricalCheck | None:
    """Check whether a ramp fits the combined reviewed polarity envelope."""
    ramp = requirement.charging_envelope
    reverse = requirement.maximum_expected_reverse_voltage_v
    if ramp is None or reverse is None:
        return None
    span = exact_measure(requirement.maximum_expected_voltage_v) + exact_measure(reverse)
    return ElectricalCheck(
        id=f"{base}/ramp-voltage-envelope",
        status=("PASS" if exact_measure(ramp.voltage_change_v) <= span else "FAIL")
        if evidence_matches
        else "NOT_APPLICABLE",
        detail=(
            f"Ramp change {ramp.voltage_change_v:g} V must fit the combined reviewed forward "
            f"and reverse voltage span. Ramp basis: {ramp.ramp_basis}."
            if evidence_matches
            else "Native capacitor identity or pins differ."
        ),
        observed=ramp.voltage_change_v if evidence_matches else None,
        unit="V" if evidence_matches else None,
    )
