"""Source-bound evidence for unmapped IC supply-pin review."""

from dataclasses import dataclass

from .design_lint_ic_decoupling_candidate_evidence import ic_decoupling_map_sha256
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .ic_decoupling_coverage import UnmappedIcSupplyPin, unmapped_ic_decoupling_pins
from .ic_decoupling_models import IcDecouplingMap
from .netlist_contract_models import NetlistContract


@dataclass(frozen=True, slots=True)
class IcDecouplingCoverageEvidence:
    observed: NetlistContract
    mapping: IcDecouplingMap
    pin: UnmappedIcSupplyPin

    def __post_init__(self) -> None:
        if self.pin not in unmapped_ic_decoupling_pins(self.observed, self.mapping):
            raise ValueError("IC supply-pin coverage must match the current source and map")


def project_ic_decoupling_coverage_evidence(
    source: IcDecouplingCoverageEvidence,
) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        rule_id="power.ic_decoupling_pin_unreviewed",
        evidence={
            "ic_reference": (source.pin.reference,),
            **(
                {"ic_reference_review": (source.pin.reference,)}
                if source.pin.is_device
                else {"power_pin": (source.pin.pin,)}
            ),
            "native_function": (source.pin.function,),
            "coverage_reason": (source.pin.reason,),
            "requirement_sha256": (ic_decoupling_map_sha256(source.mapping),),
        },
    )


@dataclass(frozen=True, slots=True)
class IcDecouplingCoverageCandidate(Candidate):
    source: IcDecouplingCoverageEvidence

    @classmethod
    def from_source(cls, source: IcDecouplingCoverageEvidence) -> "IcDecouplingCoverageCandidate":
        projection = project_ic_decoupling_coverage_evidence(source)
        target = "IC" if source.pin.is_device else "supply pin"
        return cls(
            rule_id=projection.rule_id,
            subject=f"{source.pin.pin}: IC decoupling coverage",
            message=(
                f"{source.pin.pin}: {source.pin.reason} (native identity {source.pin.function}). "
                f"Review whether this {target} needs a mapped "
                "requirement or a reasoned exclusion. A stale exclusion also requires review. "
                "The name alone cannot establish a decoupling requirement."
            ),
            evidence=projection.evidence,
            source=source,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_ic_decoupling_coverage_evidence(self.source)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("IC decoupling coverage must match its source projection")
