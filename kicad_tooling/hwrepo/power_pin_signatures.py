"""Compare reviewed power-pin signatures against native symbol metadata."""

from .casefold_mapping_lookup import casefolded_unique_index
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    ambiguous_native_pin_spellings,
    native_open_pins,
    netlist_pin_net_assignments,
)


class PowerPinSignatureIndex:
    """Reuse native evidence indexes across a power analysis."""

    def __init__(self, observed: NetlistContract) -> None:
        self._functions = casefolded_unique_index(observed.pin_functions)
        self._types = casefolded_unique_index(observed.pin_electrical_types)
        self._ambiguous = ambiguous_native_pin_spellings(observed)
        self._open = native_open_pins(observed)
        self._assignments = netlist_pin_net_assignments(observed)

    def issues(
        self,
        pin: str,
        function: str | None,
        electrical_type: str | None,
        *,
        endpoint: bool = False,
    ) -> list[str]:
        """Report missing, ambiguous or changed native pin signatures."""
        if function is None and electrical_type is None:
            return []
        key = pin.casefold()
        if key in self._ambiguous:
            return [f"{pin} native pin signature has conflicting pin spellings"]
        if key in self._open:
            return [f"{pin} native pin signature is explicitly unconnected"]
        if len(self._assignments.get(key, ())) > 1:
            return [f"{pin} native pin signature has repeated net assignments"]
        issues: list[str] = []
        for label, expected, actual in (
            ("function", function, self._functions.get(key)),
            ("electrical type", electrical_type, self._types.get(key)),
        ):
            if expected is None:
                continue
            matches = (
                actual == expected
                if label == "function"
                else (actual is not None and actual.casefold() == expected.casefold())
            )
            if not matches:
                prefix = "native" if endpoint and label == "electrical type" else "native pin"
                issues.append(
                    f"{pin} {prefix} {label} is {actual or '<unknown>'}; expected {expected}"
                )
        return issues


def power_pin_signature_issues(
    observed: NetlistContract,
    pin: str,
    function: str | None,
    electrical_type: str | None,
    *,
    endpoint: bool = False,
) -> list[str]:
    """Compare one signature when a reusable index is unavailable."""
    if function is None and electrical_type is None:
        return []
    return PowerPinSignatureIndex(observed).issues(
        pin, function, electrical_type, endpoint=endpoint
    )
