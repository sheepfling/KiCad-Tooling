"""Typed native evidence for bounded net-label spelling review."""

from dataclasses import dataclass

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_snapshot import snapshot_netlist
from .schematic_net_label_spelling import net_label_parts, net_label_typo_kind


@dataclass(frozen=True, slots=True)
class NetLabelTypoSource:
    observed: NetlistContract

    def __post_init__(self) -> None:
        object.__setattr__(self, "observed", snapshot_netlist(self.observed))


@dataclass(frozen=True, slots=True)
class NetLabelTypoEvidence:
    source: NetLabelTypoSource
    left: str
    right: str
    kind: str

    def __post_init__(self) -> None:
        if (
            self.left >= self.right
            or self.left not in self.source.observed.nets
            or self.right not in self.source.observed.nets
            or self.kind not in {"alphabetic substitution", "adjacent transposition"}
        ):
            raise ValueError("Net label typo evidence must retain an ordered native pair")
        left = net_label_parts(self.left)
        right = net_label_parts(self.right)
        if (
            left is None
            or right is None
            or left[0] != right[0]
            or len(left[1]) != len(right[1])
            or net_label_typo_kind(left[1], right[1]) != self.kind
        ):
            raise ValueError("Net label typo evidence must match the native spelling difference")


def project_net_label_typo(evidence: NetLabelTypoEvidence) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        rule_id="schematic.net_label_typo",
        evidence={
            f"net:{name}": tuple(sorted(evidence.source.observed.nets[name]))
            for name in (evidence.left, evidence.right)
        },
    )


@dataclass(frozen=True, slots=True)
class NetLabelTypoCandidate(Candidate):
    source_evidence: NetLabelTypoEvidence

    @classmethod
    def from_source_evidence(cls, source: NetLabelTypoEvidence) -> "NetLabelTypoCandidate":
        projection = project_net_label_typo(source)
        return cls(
            rule_id=projection.rule_id,
            subject=f"net label spelling: {source.left} / {source.right}",
            message=(
                f"These native net labels differ by an {source.kind}. Review whether the "
                "separate nets are intentional. No connection is inferred."
            ),
            evidence=projection.evidence,
            source_evidence=source,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_net_label_typo(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Net label typo candidate must match native evidence")
