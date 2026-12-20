"""Compare reviewed power-pin signatures against native symbol metadata."""

from .native_exact_pin_evidence import (
    exact_pin_assignments,
    exact_pin_metadata,
    native_pin_assignment_issue,
)
from .native_pin_identity import native_pin_key
from .netlist_contract_models import NetlistContract


class PowerPinSignatureIndex:
    """Reuse native evidence indexes across a power analysis."""

    def __init__(self, observed: NetlistContract) -> None:
        self._observed = observed
        self._native_functions = observed.pin_functions
        self._native_types = observed.pin_electrical_types
        self._assignments = exact_pin_assignments(observed)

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
        if native_pin_key(pin) not in self._assignments:
            issue = native_pin_assignment_issue(self._observed, pin)
            if issue is not None:
                if issue.startswith("has "):
                    issue = "has " + issue.removeprefix("has ")
                return [f"{pin} native pin signature {issue}"]
            return [f"{pin} native pin signature has no unique connected assignment"]
        issues: list[str] = []
        for label, expected, actual in (
            ("function", function, exact_pin_metadata(self._native_functions, pin)),
            ("electrical type", electrical_type, exact_pin_metadata(self._native_types, pin)),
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
