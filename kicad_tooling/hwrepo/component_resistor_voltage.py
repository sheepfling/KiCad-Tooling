"""Compare reviewed resistor voltage and conservative voltage-derived power."""

from fractions import Fraction

from .component_rating_models import ComponentPowerRatingRequirement
from .electrical_report_models import ElectricalCheck


def resistor_voltage_checks(
    requirement: ComponentPowerRatingRequirement, base: str, evidence_matches: bool
) -> tuple[ElectricalCheck, ...]:
    voltage = requirement.resistor_voltage
    if voltage is None:
        return ()
    if not evidence_matches:
        return tuple(
            ElectricalCheck(
                id=f"{base}/{name}",
                status="NOT_APPLICABLE",
                detail="Resistor voltage was not compared because native identity or pins differ.",
            )
            for name in ("resistor-working-voltage", "resistor-voltage-power")
        )
    power = Fraction(str(voltage.maximum_rms_voltage_v)) ** 2 / Fraction(
        str(voltage.minimum_resistance_ohm)
    )
    return (
        ElectricalCheck(
            id=f"{base}/resistor-working-voltage",
            status="PASS"
            if voltage.maximum_peak_voltage_v <= voltage.allowable_peak_working_voltage_v
            else "FAIL",
            detail=(
                f"Peak {voltage.maximum_peak_voltage_v:g} V versus reviewed working limit "
                f"{voltage.allowable_peak_working_voltage_v:g} V. Basis: {voltage.rating_basis}."
            ),
        ),
        ElectricalCheck(
            id=f"{base}/resistor-voltage-power",
            status="PASS"
            if power <= Fraction(str(requirement.maximum_expected_power_w))
            else "FAIL",
            detail=(
                f"RMS voltage squared over minimum resistance gives {power} W versus declared "
                f"{requirement.maximum_expected_power_w:g} W. Voltage: {voltage.voltage_basis}. "
                f"Resistance: {voltage.resistance_basis}."
            ),
        ),
    )
