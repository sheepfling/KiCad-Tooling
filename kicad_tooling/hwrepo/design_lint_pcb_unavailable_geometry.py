"""Source-bound unavailable PCB geometry review candidates."""

from dataclasses import dataclass

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate


@dataclass(frozen=True, slots=True)
class UnavailablePcbGeometryEvidence:
    board_path: str
    issue: str
    board_sha256: str | None

    def __post_init__(self) -> None:
        if not self.board_path or not self.issue:
            raise ValueError("Unavailable geometry evidence requires a board and issue")

    def projection(self) -> dict[str, tuple[str, ...]]:
        """Return the retained report evidence."""
        result = {"board_path": (self.board_path,), "issue": (self.issue,)}
        if self.board_sha256 is not None:
            result["board_sha256"] = (self.board_sha256,)
        return result


@dataclass(frozen=True, slots=True)
class UnavailablePcbGeometryCandidate(Candidate):
    source_evidence: UnavailablePcbGeometryEvidence
    expected_rule: DesignLintRuleId
    review_name: str
    subject_suffix: str

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        if (
            self.rule_id != self.expected_rule
            or self.subject != f"{self.source_evidence.board_path}#{self.subject_suffix}-geometry"
            or self.message
            != f"Placed {self.subject_suffix} {self.review_name} review is incomplete."
            or self.evidence != self.source_evidence.projection()
        ):
            raise ValueError("Unavailable geometry fields must match source evidence")


def unavailable_pcb_via_candidate(
    rule_id: DesignLintRuleId,
    review_name: str,
    board_path: str,
    issue: str,
    board_sha256: str | None,
    subject_suffix: str = "microvia",
) -> UnavailablePcbGeometryCandidate:
    """Represent missing native evidence for one microvia review."""
    source = UnavailablePcbGeometryEvidence(board_path, issue, board_sha256)
    return UnavailablePcbGeometryCandidate(
        rule_id,
        f"{board_path}#{subject_suffix}-geometry",
        f"Placed {subject_suffix} {review_name} review is incomplete.",
        source.projection(),
        source,
        rule_id,
        review_name,
        subject_suffix,
    )
