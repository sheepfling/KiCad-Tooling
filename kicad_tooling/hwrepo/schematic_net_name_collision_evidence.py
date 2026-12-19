"""Source-bound evidence for distinct native nets with equivalent spelling."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .schematic_net_name_collision_scan import NetNameCollisionScan


@dataclass(frozen=True, slots=True)
class NetNameCollisionEvidence:
    """Retain the exact native names and pin membership behind one finding."""

    scan: NetNameCollisionScan
    names: tuple[str, ...]

    def __post_init__(self) -> None:
        if len(self.names) < 2 or self.names != tuple(sorted(set(self.names))):
            raise ValueError("Net name collision requires distinct ordered names")
        key = self.names[0].strip().casefold()
        if not key or any(name not in self.scan.observed.nets for name in self.names):
            raise ValueError("Net name collision must match current native electrical names")
        expected = self.scan.groups.get(key, ())
        if self.names != expected:
            raise ValueError("Net name collision must retain the complete native name group")


def project_net_name_collision(source: NetNameCollisionEvidence) -> CandidateEvidenceProjection:
    """Project exact native memberships into the stable report format."""
    return CandidateEvidenceProjection(
        rule_id="schematic.net_name_spelling_collision",
        evidence={
            f"net:{name}": tuple(sorted(source.scan.observed.nets[name])) for name in source.names
        },
    )


@dataclass(frozen=True, slots=True)
class NetNameCollisionCandidate(Candidate):
    """A candidate whose report fields match its retained native evidence."""

    source_evidence: NetNameCollisionEvidence

    @classmethod
    def from_source_evidence(cls, source: NetNameCollisionEvidence) -> NetNameCollisionCandidate:
        projection = project_net_name_collision(source)
        return cls(
            rule_id=projection.rule_id,
            subject=f"net name spelling: {source.names[0].strip().casefold()}",
            message=(
                "Distinct native electrical nets have names that differ only in case or "
                "surrounding whitespace. Review whether the separation is intentional. "
                "The names alone do not establish that the nets should be joined."
            ),
            evidence=projection.evidence,
            source_evidence=source,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_net_name_collision(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Net name collision candidate must match its native evidence")
