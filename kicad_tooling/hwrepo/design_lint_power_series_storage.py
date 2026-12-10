"""Assemble review candidates for high-capacitance series-cell motifs."""

from __future__ import annotations

from .design_lint_power_candidate_evidence import PowerCandidate
from .netlist_contract_models import NetlistContract
from .power_series_capacitor_balance import series_capacitor_balance_reviews

RULE_ID = "power.series_capacitor_balance_review"


def series_capacitor_balance_candidates(
    observed: NetlistContract,
) -> tuple[PowerCandidate, ...]:
    """Report simple large-capacitor chains without a visible shunt per cell."""
    findings: list[PowerCandidate] = []
    for source in series_capacitor_balance_reviews(observed):
        cell_references = tuple(cell.reference for cell in source.cells)
        missing = ", ".join(source.cells_without_visible_shunts)
        findings.append(
            PowerCandidate.from_source_evidence(
                source,
                subject=(f"{', '.join(cell_references)}: series high-capacitance balance review"),
                message=(
                    "These explicitly high-capacitance components form a simple series chain, "
                    f"but no recognized direct resistor spans {missing}. Review whether voltage "
                    "balancing is required and whether an active or module-integrated method is "
                    "documented. The value and net pattern do not identify EDLC technology or "
                    "establish that balancing is required; a visible resistor does not establish "
                    "adequate sizing."
                ),
            )
        )
    return tuple(findings)
