"""Review assigned passive connector contacts with named supply functions."""

from __future__ import annotations

from .connector_coverage_models import ConnectorCoverageReport
from .connector_identity import connector_power_function_key
from .design_lint_connectors_unreviewed_pin_evidence import (
    current_unreviewed_assigned_connector_pins,
    unreviewed_connector_pin_candidate_evidence,
)
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract

RULE_ID: DesignLintRuleId = "connector.unreviewed_passive_supply_assignment"


def unreviewed_passive_supply_candidates(
    observed: NetlistContract,
    coverage: ConnectorCoverageReport | None,
    native_netlist_sha256: Digest | None,
) -> tuple[Candidate, ...]:
    """Prompt for assigned passive supply contacts missing an authored pinout role."""
    if coverage is None or coverage.inventory_review_basis is None or native_netlist_sha256 is None:
        return ()

    candidates: list[Candidate] = []
    for entry, pin in current_unreviewed_assigned_connector_pins(observed, coverage):
        if pin.electrical_type is None or pin.electrical_type.strip().casefold() != "passive":
            continue
        function = pin.symbol_function or ""
        supply_category = connector_power_function_key(function)
        if supply_category is None:
            continue

        candidates.append(
            Candidate(
                rule_id=RULE_ID,
                subject=(
                    f"{pin.component_pin}: assigned passive supply contact is not in "
                    "connector review"
                ),
                message=(
                    f"KiCad gives this passive connector contact the supply-like function "
                    f"{function!r} and assigns it to {', '.join(pin.nets)}, but the "
                    "project-owned connector review leaves the pin unaccounted. Review the "
                    "approved pinout and record its role, or a reason that it is outside the "
                    "interface. The function text does not establish the contact's voltage, "
                    "direction, board role, or a required shared connection, and schematic "
                    "assignment does not prove PCB continuity."
                ),
                evidence={
                    **unreviewed_connector_pin_candidate_evidence(
                        coverage, entry, pin, native_netlist_sha256
                    ),
                    "recognized_supply_category": (supply_category,),
                },
            )
        )
    return tuple(candidates)
