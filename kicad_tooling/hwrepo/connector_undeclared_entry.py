"""Build coverage evidence for a connector without a project review."""

from .connector_coverage_models import ConnectorCoverageEntry
from .connector_unreviewed_pins import unreviewed_component_pin_evidence
from .netlist_contract_models import NetlistContract


def undeclared_connector_entry(
    observed: NetlistContract, reference: str, nets_by_pin: dict[str, set[str]]
) -> ConnectorCoverageEntry:
    native_pins = observed.component_pin_numbers.get(reference)
    unaccounted = () if native_pins is None else tuple(sorted(native_pins))
    issues = ["No project-owned interface or not-applicable review is declared"]
    if native_pins is None:
        issues.append("Native netlist has no complete pin-number inventory for this reference")
    return ConnectorCoverageEntry(
        reference=reference,
        status="UNDECLARED",
        component_pins_unaccounted=unaccounted,
        unreviewed_component_pin_evidence=unreviewed_component_pin_evidence(
            observed, reference, unaccounted, nets_by_pin
        ),
        issues=tuple(issues),
    )
