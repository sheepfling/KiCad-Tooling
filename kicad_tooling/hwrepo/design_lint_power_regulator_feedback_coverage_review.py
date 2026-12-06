"""Prompt for a project-authored decision on recognizable feedback dividers."""

from __future__ import annotations

from .design_lint_power_candidate_evidence import PowerCandidate
from .design_lint_power_regulator_feedback_coverage_evidence import (
    RegulatorFeedbackCoverageFindingEvidence,
)
from .design_lint_power_regulator_feedback_pattern import (
    regulator_feedback_divider_patterns,
)
from .design_lint_types import Candidate
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .regulator_feedback_models import RegulatorFeedbackCoverageReport

RULE_ID = "power.regulator_feedback_map_coverage_missing"


def regulator_feedback_map_coverage_candidates(
    observed: NetlistContract,
    feedback_coverage: RegulatorFeedbackCoverageReport | None,
    native_netlist_sha256: Digest | None,
) -> tuple[Candidate, ...]:
    """Review only clear native divider patterns when no feedback map was requested."""
    if (
        feedback_coverage is None
        or feedback_coverage.status != "NOT_REQUESTED"
        or native_netlist_sha256 is None
    ):
        return ()
    findings: list[Candidate] = []
    for pattern in regulator_feedback_divider_patterns(observed):
        source = RegulatorFeedbackCoverageFindingEvidence(
            observed=observed,
            feedback_coverage=feedback_coverage,
            native_netlist_sha256=native_netlist_sha256,
            pattern=pattern,
        )
        findings.append(
            PowerCandidate.from_source_evidence(
                source,
                subject=(
                    f"{pattern.reference}: native feedback divider has no authored requirement"
                ),
                message=(
                    f"Native pin functions and fitted resistors show a bounded feedback-divider "
                    f"pattern at {pattern.reference} ({pattern.feedback_pin} on "
                    f"{pattern.feedback_net}, {pattern.output_pin} on {pattern.output_net}). "
                    "Review whether this device is an adjustable regulator and author an exact "
                    "regulator_feedback_map requirement if the pattern applies. Otherwise set "
                    "this rule off or ignore this exact finding with a reason. Pin functions "
                    "and topology do not establish device identity, required output, electrical "
                    "adequacy, or PCB continuity."
                ),
            )
        )
    return tuple(findings)
