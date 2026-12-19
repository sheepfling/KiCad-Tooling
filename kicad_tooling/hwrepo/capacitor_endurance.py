"""Compare service hours within a reviewed capacitor thermal endurance scope."""

from fractions import Fraction

from .capacitor_endurance_voltage import endurance_voltage_check
from .capacitor_ripple_loss import ripple_band_loss
from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .rating_utilization import exact_measure


def endurance_checks(
    requirement: ComponentVoltageRatingRequirement, base: str, applicable: bool
) -> tuple[ElectricalCheck, ...]:
    spectrum = requirement.ripple_spectrum
    if spectrum is None or spectrum.endurance is None or spectrum.thermal is None:
        return ()
    endurance, thermal = spectrum.endurance, spectrum.thermal
    ids = (f"{base}/endurance-temperature-scope", f"{base}/endurance-service-hours")
    voltage = endurance_voltage_check(requirement, endurance, base, applicable)
    voltage_checks = (voltage,) if voltage is not None else ()
    if not applicable:
        return (
            tuple(
                ElectricalCheck(id=id_, status="NOT_APPLICABLE", detail="Native evidence differs.")
                for id_ in ids
            )
            + voltage_checks
        )
    temperature: Fraction = exact_measure(thermal.maximum_ambient_c) + (
        ripple_band_loss(spectrum) + exact_measure(thermal.maximum_other_loss_w)
    ) * exact_measure(thermal.thermal_resistance_c_per_w)
    esr = thermal.esr_temperature_scope
    scope = (
        (
            esr is None
            or (
                esr.minimum_esr_c <= endurance.minimum_component_c
                and esr.minimum_esr_c <= esr.minimum_ambient_c
                and temperature <= exact_measure(esr.maximum_esr_c)
            )
        )
        and endurance.minimum_rated_c <= endurance.minimum_component_c
        and temperature <= exact_measure(endurance.maximum_rated_c)
        and exact_measure(endurance.minimum_component_c) <= temperature
    )
    return voltage_checks + (
        ElectricalCheck(
            id=ids[0],
            status="PASS" if scope else "FAIL",
            detail=(
                f"Calculated upper node temperature {temperature} C and reviewed lower "
                f"bound must fit endurance and ESR scope. {endurance.conditions_basis}."
            ),
        ),
        ElectricalCheck(
            id=ids[1],
            status=(
                "PASS"
                if endurance.required_service_h <= endurance.minimum_rated_endurance_h
                else "FAIL"
            )
            if scope and (voltage is None or voltage.status == "PASS")
            else "NOT_APPLICABLE",
            detail=(
                f"Required service {endurance.required_service_h:g} h versus reviewed "
                f"minimum endurance {endurance.minimum_rated_endurance_h:g} h. "
                f"Service: {endurance.service_basis}. Rating: {endurance.rating_basis}."
            ),
        ),
    )
