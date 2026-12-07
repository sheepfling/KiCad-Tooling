"""Review named open connector contacts with free or unspecified pin types."""

from __future__ import annotations

from .connector_coverage_models import ConnectorCoverageReport
from .connector_identity import (
    connector_power_function_key,
    has_meaningful_pin_function,
    is_return_function,
    pin_function_is_generic,
)
from .design_lint_connectors_unreviewed_pin_evidence import (
    current_unreviewed_open_connector_pins,
    unreviewed_connector_pin_candidate_evidence,
)
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract

RULE_ID: DesignLintRuleId = "connector.unreviewed_open_untyped_contact"
_UNTYPED_ELECTRICAL_TYPES = frozenset({"free", "unspecified"})


def unreviewed_open_untyped_contact_candidates(
    observed: NetlistContract,
    coverage: ConnectorCoverageReport | None,
    native_netlist_sha256: Digest | None,
) -> tuple[Candidate, ...]:
    """Prompt for open free/unspecified connector contacts lacking pinout review."""
    if coverage is None or coverage.inventory_review_basis is None or native_netlist_sha256 is None:
        return ()

    candidates: list[Candidate] = []
    for entry, pin in current_unreviewed_open_connector_pins(observed, coverage):
        electrical_type = (pin.electrical_type or "").strip().casefold()
        if electrical_type not in _UNTYPED_ELECTRICAL_TYPES:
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
                    f"{pin.component_pin}: open {electrical_type} connector contact "
                    "is not in connector review"
                ),
                message=(
                    f"KiCad gives this open connector contact the native electrical type "
                    f"{electrical_type!r} and function {function!r}, but the project-owned "
                    "connector review leaves the pin unaccounted. Review the approved pinout "
                    "and record its role or an intentional-open reason. The symbol function "
                    "and electrical type do not establish the contact role or whether it must "
                    "connect to another pin. Schematic assignment does not prove PCB continuity."
                ),
                evidence=unreviewed_connector_pin_candidate_evidence(
                    coverage, entry, pin, native_netlist_sha256
                ),
            )
        )
    return tuple(candidates)
