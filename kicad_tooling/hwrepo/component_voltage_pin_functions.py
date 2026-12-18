"""Bind reviewed component-rating terminal roles to native pin functions."""

from .casefold_mapping_lookup import casefolded_unique_index
from .component_rating_models import (
    ComponentPowerRatingRequirement,
    ComponentVoltageRatingRequirement,
)
from .electrical_report_models import ElectricalCheck
from .netlist_contract_models import NetlistContract


def rating_pin_function_checks(
    requirement: ComponentVoltageRatingRequirement | ComponentPowerRatingRequirement,
    observed: NetlistContract,
    base: str,
) -> tuple[ElectricalCheck, ...]:
    """Compare explicitly authored functions, preserving legacy output when unset."""
    if requirement.expected_pin_functions is None:
        return ()
    functions = casefolded_unique_index(observed.pin_functions)
    checks: list[ElectricalCheck] = []
    for index, (pin, expected) in enumerate(
        zip(requirement.pins, requirement.expected_pin_functions, strict=True), start=1
    ):
        actual = functions.get(pin.casefold())
        matches = actual is not None and actual.casefold() == expected.casefold()
        checks.append(
            ElectricalCheck(
                id=f"{base}/pin-{index}-function",
                status="PASS" if matches else "FAIL",
                detail=f"{pin} has native function {actual or 'unknown'}; expected {expected}.",
            )
        )
    return tuple(checks)
