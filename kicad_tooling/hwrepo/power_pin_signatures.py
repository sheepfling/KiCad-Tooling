"""Compare reviewed power-pin signatures against native symbol metadata."""

from .casefold_mapping_lookup import lookup_unique_casefold
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    ambiguous_native_pin_spellings,
    native_open_pins,
    netlist_pin_net_assignments,
)


def power_pin_signature_issues(
    observed: NetlistContract,
    pin: str,
    function: str | None,
    electrical_type: str | None,
    *,
    endpoint: bool = False,
) -> list[str]:
    """Report missing, ambiguous or changed native pin signatures."""
    if function is None and electrical_type is None:
        return []
    issues: list[str] = []
    key = pin.casefold()
    unreliable = (
        key in ambiguous_native_pin_spellings(observed)
        or key in native_open_pins(observed)
        or len(netlist_pin_net_assignments(observed).get(key, ())) > 1
    )
    for label, expected, mapping in (
        ("function", function, observed.pin_functions),
        ("electrical type", electrical_type, observed.pin_electrical_types),
    ):
        if expected is None:
            continue
        actual = lookup_unique_casefold(mapping, pin)
        matches = (
            actual == expected
            if label == "function"
            else (actual is not None and actual.casefold() == expected.casefold())
        )
        if unreliable or not matches:
            prefix = "native" if endpoint and label == "electrical type" else "native pin"
            issues.append(f"{pin} {prefix} {label} is {actual or '<unknown>'}; expected {expected}")
    return issues
