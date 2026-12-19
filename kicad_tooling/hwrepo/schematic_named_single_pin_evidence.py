"""Typed source evidence for named singleton net review."""

from dataclasses import dataclass

from .design_lint_types import Candidate, CandidateEvidenceProjection
from .schematic_named_single_pin_scan import NamedSinglePinScan


@dataclass(frozen=True, slots=True)
class NamedSinglePinEvidence:
    """Validate a finding against the immutable native scan."""

    scan: NamedSinglePinScan
    net: str
    pin: str
    symbol: str

    def __post_init__(self) -> None:
        if self.scan.members.get(self.net) != (self.pin, self.symbol):
            raise ValueError("Named singleton evidence must match the native scan")


def project_named_single_pin(source: NamedSinglePinEvidence) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        rule_id="schematic.named_single_pin_net",
        evidence={"net": (source.net,), "pin": (source.pin,), "symbol": (source.symbol,)},
    )


@dataclass(frozen=True, slots=True)
class NamedSinglePinCandidate(Candidate):
    source_evidence: NamedSinglePinEvidence

    @classmethod
    def from_source_evidence(cls, source: NamedSinglePinEvidence) -> "NamedSinglePinCandidate":
        projection = project_named_single_pin(source)
        return cls(
            rule_id=projection.rule_id,
            subject=f"named singleton net: {source.net}",
            message=(
                "This named native net has one fitted physical pin. Review the intended "
                "connection or document an external connection or test point."
            ),
            evidence=projection.evidence,
            source_evidence=source,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_named_single_pin(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Named singleton candidate must match its native evidence")
