"""Review assigned passive connector contacts omitted from the authored pinout."""

from __future__ import annotations

from .connector_coverage_models import ConnectorCoverageReport
from .connector_identity import (
    connector_power_function_key,
    has_meaningful_pin_function,
    is_return_function,
    pin_function_is_generic,
)
from .design_lint_connectors_unreviewed_pin_evidence import (
    current_unreviewed_assigned_connector_pins,
    unreviewed_connector_pin_candidate_evidence,
)
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract

RULE_ID: DesignLintRuleId = "connector.unreviewed_passive_contact_assignment"


def unreviewed_passive_contact_candidates(
    observed: NetlistContract,
    coverage: ConnectorCoverageReport | None,
    native_netlist_sha256: Digest | None,
) -> tuple[Candidate, ...]:
    """Prompt for assigned, named passive connector contacts missing pinout review."""
    if coverage is None or coverage.inventory_review_basis is None or native_netlist_sha256 is None:
        return ()

    candidates: list[Candidate] = []
    for entry, pin in current_unreviewed_assigned_connector_pins(observed, coverage):
        if pin.electrical_type is None or pin.electrical_type.strip().casefold() != "passive":
            continue
        function = pin.symbol_function
        if (
            function is None
            or not has_meaningful_pin_function(function)
            or pin_function_is_generic(function)
        ):
            continue
        if connector_power_function_key(function) is not None or is_return_function(function):
            continue

        candidates.append(
            Candidate(
                rule_id=RULE_ID,
                subject=(
                    f"{pin.component_pin}: assigned passive connector contact is not in "
                    "connector review"
                ),
                message=(
                    f"KiCad gives this passive connector contact the native function "
                    f"{function!r} and assigns it to {', '.join(pin.nets)}, but the "
                    "project-owned connector review leaves the pin unaccounted. Review the "
                    "approved pinout and record the contact's role or a reason it is outside "
                    "the interface. Function text does not establish whether this is a signal, "
                    "power, return, shield, or chassis contact, or whether it must connect to "
                    "another pin. Schematic assignment does not prove PCB continuity."
                ),
                evidence=unreviewed_connector_pin_candidate_evidence(
                    coverage, entry, pin, native_netlist_sha256
                ),
            )
        )
    return tuple(candidates)
