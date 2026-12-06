"""Review assigned connector power-output pins missing from the authored pinout."""

from __future__ import annotations

from .connector_coverage_models import ConnectorCoverageReport
from .design_lint_connectors_unreviewed_pin_evidence import (
    current_unreviewed_assigned_connector_pins,
    unreviewed_connector_pin_candidate_evidence,
)
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract

RULE_ID: DesignLintRuleId = "connector.unreviewed_power_output_assignment"


def unreviewed_connected_power_output_candidates(
    observed: NetlistContract,
    coverage: ConnectorCoverageReport | None,
    native_netlist_sha256: Digest | None,
) -> tuple[Candidate, ...]:
    """Prompt when an inventoried connector power output has a net but no pinout disposition."""
    if coverage is None or coverage.inventory_review_basis is None or native_netlist_sha256 is None:
        return ()

    candidates: list[Candidate] = []
    for entry, pin in current_unreviewed_assigned_connector_pins(observed, coverage):
        if pin.electrical_type is None or pin.electrical_type.strip().casefold() != "power_out":
            continue
        candidates.append(
            Candidate(
                rule_id=RULE_ID,
                subject=(
                    f"{pin.component_pin}: assigned native power-output contact is not in "
                    "connector review"
                ),
                message=(
                    f"KiCad classifies this connector contact as power_out and assigns it to "
                    f"{', '.join(pin.nets)}, but the project-owned connector review leaves "
                    "the pin unaccounted. Review the approved pinout and record its interface "
                    "role, or a reason that it is outside the interface. The native electrical "
                    "type does not establish that the contact is a board power source or that a "
                    "peer contact must share its net, and schematic assignment does not prove "
                    "PCB continuity."
                ),
                evidence=unreviewed_connector_pin_candidate_evidence(
                    coverage, entry, pin, native_netlist_sha256
                ),
            )
        )
    return tuple(candidates)
