"""Check explicitly required power-good pull-ups against native connectivity."""

from decimal import Decimal

from .casefold_mapping_lookup import lookup_unique_casefold
from .netlist_contract_models import NetlistContract
from .power_sequence_models import PowerSequenceStageRequirement
from .power_sequence_parallel_pullups import other_power_good_resistor_branches
from .power_sequence_resistor_power import power_good_resistor_power_issues
from .power_sequence_resistor_voltage import power_good_resistor_voltage_issues
from .resistor_paths import direct_resistors, resistance_decimal_ohms


def power_good_pullup_issues(
    stage: PowerSequenceStageRequirement, observed: NetlistContract
) -> tuple[str, ...]:
    """Require the named fitted Device:R to directly join the signal and supply."""
    requirement = stage.power_good_pullup
    if requirement is None or stage.power_good is None:
        return ()
    reference = requirement.reference
    component = lookup_unique_casefold(observed.components, reference)
    if component is None:
        return (f"Required power-good pull-up {reference} is absent or ambiguous",)
    issues: list[str] = [
        *power_good_resistor_power_issues(requirement),
        *power_good_resistor_voltage_issues(requirement),
    ]
    if component.footprint != requirement.footprint:
        issues.append(
            f"{reference} footprint is {component.footprint or '<empty>'}; "
            f"expected {requirement.footprint}"
        )
    if requirement.part_id is not None and (
        component.part_id is None or component.part_id.casefold() != requirement.part_id.casefold()
    ):
        issues.append(
            f"{reference} PART_ID is {component.part_id or '<unknown>'}; "
            f"expected {requirement.part_id}"
        )
    resistors = [
        item
        for item in direct_resistors(
            observed, include_device_r_symbol=True, require_device_r_symbol=True
        )
        if item.reference.casefold() == reference.casefold()
    ]
    if len(resistors) != 1:
        issues.append(
            f"{reference} is not a fitted, uniquely connected native Device:R with two pins"
        )
        return tuple(issues)
    resistor = resistors[0]
    if {resistor.first_net, resistor.second_net} != {
        stage.power_good.net,
        requirement.supply_net,
    }:
        issues.append(
            f"{reference} joins {resistor.first_net} and {resistor.second_net}; "
            f"expected {stage.power_good.net} and {requirement.supply_net}"
        )
    for other, net in other_power_good_resistor_branches(observed, reference, stage.power_good.net):
        issues.append(
            f"{other} is a parallel path across {reference}; "
            "the single pull-up model cannot establish the electrical bounds"
            if net == requirement.supply_net
            else f"{other} connects power-good to {net}; review this additional branch "
            "before applying the single pull-up model"
        )
    resistance = resistance_decimal_ohms(component.value)
    if resistance is None or not (
        Decimal(str(requirement.minimum_ohms))
        <= resistance
        <= Decimal(str(requirement.maximum_ohms))
    ):
        issues.append(
            f"{reference} value {component.value} is outside "
            f"{requirement.minimum_ohms}–{requirement.maximum_ohms} ohms"
        )
    return tuple(issues)
