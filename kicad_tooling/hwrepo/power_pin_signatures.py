"""Compare reviewed power-pin signatures against native symbol metadata."""

from .casefold_mapping_lookup import lookup_unique_casefold
from .netlist_contract_models import NetlistContract


def power_pin_signature_issues(
    observed: NetlistContract,
    pin: str,
    function: str | None,
    electrical_type: str | None,
    *,
    endpoint: bool = False,
) -> list[str]:
    """Report missing, ambiguous or changed native pin signatures."""
    issues: list[str] = []
    for label, expected, mapping in (
        ("function", function, observed.pin_functions),
        ("electrical type", electrical_type, observed.pin_electrical_types),
    ):
        if expected is None:
            continue
        actual = lookup_unique_casefold(mapping, pin)
        if actual is None or actual.casefold() != expected.casefold():
            prefix = "native" if endpoint and label == "electrical type" else "native pin"
            issues.append(f"{pin} {prefix} {label} is {actual or '<unknown>'}; expected {expected}")
    return issues
