"""Review missing regulator-passive coverage for mapped feedback applications."""

from __future__ import annotations

from .design_lint_power_candidate_evidence import PowerCandidate
from .design_lint_regulator_passive_candidate_evidence import (
    RegulatorPassiveMapCoverageFindingEvidence,
)
from .design_lint_types import Candidate
from .model_primitives import Digest
from .regulator_feedback_models import RegulatorFeedbackCoverageReport
from .regulator_passive_models import RegulatorPassiveTopologyMap

RULE_ID = "power.regulator_passive_topology_map_coverage_missing"


def regulator_passive_map_coverage_candidates(
    feedback_coverage: RegulatorFeedbackCoverageReport | None,
    passive_requirements: RegulatorPassiveTopologyMap | None,
    netlist_sha256: Digest | None,
) -> tuple[Candidate, ...]:
    """Prompt when a complete feedback map has no matching passive decision."""
    if (
        feedback_coverage is None
        or feedback_coverage.status not in {"COMPLETE", "INCOMPLETE"}
        or netlist_sha256 is None
        or feedback_coverage.netlist_sha256 != netlist_sha256
    ):
        return ()
    covered_references: set[str] = set()
    if passive_requirements is not None:
        covered_references = {
            item.regulator.reference.casefold() for item in passive_requirements.requirements
        }
    findings: list[Candidate] = []
    for entry in feedback_coverage.entries:
        reference = entry.regulator_reference
        if entry.status != "COMPLETE" or reference.casefold() in covered_references:
            continue
        source = RegulatorPassiveMapCoverageFindingEvidence(
            coverage=feedback_coverage,
            requirements=passive_requirements,
            regulator_reference=reference,
        )
        findings.append(
            PowerCandidate.from_source_evidence(
                source,
                subject=f"{reference}: regulator passive-map coverage is missing",
                message=(
                    f"The source-bound feedback requirement {entry.id!r} is complete for "
                    f"{reference}, but no required-passive topology decision covers that "
                    "regulator. Review the application requirements and add an exact passive "
                    "map if needed, or record a scoped decision that no discrete-passive map "
                    "applies. This prompt does not infer that any passive is required or verify "
                    "the project-authored feedback basis."
                ),
            )
        )
    return tuple(findings)
