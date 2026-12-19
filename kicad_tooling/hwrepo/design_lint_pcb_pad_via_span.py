"""Bind required via-span findings to native inventory and authored scope."""

from dataclasses import dataclass, field
from typing import Literal

from .design_lint_pcb_coverage_common import PcbGeometrySourceEvidence
from .design_lint_pcb_settings_candidate import validate_pcb_settings_candidate
from .design_lint_pcb_unavailable_geometry import (
    UnavailablePcbGeometryCandidate,
    unavailable_pcb_via_candidate,
)
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .pcb_connectivity_observations import PcbViaObservation
from .pcb_pad_via_span import (
    PcbPadViaSpan,
    PcbPadViaSpanMap,
    pad_via_span_observation,
)

RULE_ID: Literal["pcb.pad_via_span_incomplete"] = "pcb.pad_via_span_incomplete"


@dataclass(frozen=True, slots=True)
class PadViaSpanScan:
    source: PcbGeometrySourceEvidence
    requirements: PcbPadViaSpanMap
    missing: tuple[tuple[PcbPadViaSpan, tuple[PcbViaObservation, ...], bool], ...] = field(
        init=False
    )

    def __post_init__(self) -> None:
        if self.source.snapshot.kicad_version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Required via span needs a reviewed KiCad version")
        if self.source.board_sha256 != self.source.snapshot.board_sha256:
            raise ValueError("Required via span board differs from native evidence")
        missing: list[tuple[PcbPadViaSpan, tuple[PcbViaObservation, ...], bool]] = []
        for req in sorted(self.requirements.requirements, key=lambda item: item.id.casefold()):
            _, vias, valid = pad_via_span_observation(self.source.snapshot, req)
            if not valid or len(vias) < req.minimum_count:
                missing.append((req, vias, valid))
        object.__setattr__(self, "missing", tuple(missing))


@dataclass(frozen=True, slots=True)
class PadViaSpanEvidence:
    scan: PadViaSpanScan
    requirement: PcbPadViaSpan
    observed: tuple[PcbViaObservation, ...]
    identity_valid: bool

    def __post_init__(self) -> None:
        if (self.requirement, self.observed, self.identity_valid) not in self.scan.missing:
            raise ValueError("Required via span must match source evidence")


def _projection(source: PadViaSpanEvidence) -> CandidateEvidenceProjection:
    from .evidence import digest_bytes

    evidence, req = source.scan.source, source.requirement
    pads = tuple(p for p in evidence.snapshot.pads if p.pad.casefold() == req.pad.casefold())
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "board_path": (evidence.board_path,),
            "board_sha256": (evidence.board_sha256,),
            "snapshot_sha256": (evidence.snapshot_sha256,),
            "probe_sha256": (evidence.probe_sha256,),
            "kicad_version": (evidence.snapshot.kicad_version,),
            "image": (evidence.snapshot.image,),
            "requirement_sha256": (
                digest_bytes(source.scan.requirements.model_dump_json().encode()),
            ),
            "requirement_id": (req.id,),
            "requirement_basis": (req.basis,),
            "net": (req.net,),
            "pad": (req.pad,),
            "footprint": (req.footprint,),
            "identity_valid": (str(source.identity_valid).lower(),),
            "observed_pad_identity": tuple(
                f"{p.pad}|{p.footprint}|{p.net or '<unassigned>'}|{'DNP' if p.dnp else 'fitted'}"
                for p in pads
            ),
            "span": (req.kind, req.start_layer, req.end_layer),
            "minimum_count": (str(req.minimum_count),),
            "maximum_center_distance_nm": (
                str(req.maximum_center_distance_nm)
                if req.maximum_center_distance_nm is not None
                else "unbounded",
            ),
            "observed_via_ids": tuple(v.id for v in source.observed),
        },
    )


def _subject(source: PadViaSpanEvidence) -> str:
    return f"{source.scan.source.board_path}#pad-via-span {source.requirement.id}"


def _message(source: PadViaSpanEvidence) -> str:
    if not source.identity_valid:
        return (
            f"Native pad identity for {source.requirement.pad} could not be verified. "
            "Review the mapped footprint, net, fitted state and any required unique pad center."
        )
    distance = (
        f" within {source.requirement.maximum_center_distance_nm} nm of the pad center"
        if source.requirement.maximum_center_distance_nm is not None
        else ""
    )
    return (
        f"Native pad connectivity has {len(source.observed)} matching via centers{distance} for "
        f"{source.requirement.id}; the project requires {source.requirement.minimum_count}. "
        "Review the mapped layer transition."
    )


@dataclass(frozen=True, slots=True)
class PadViaSpanCandidate(Candidate):
    source_evidence: PadViaSpanEvidence

    def __post_init__(self) -> None:
        source = self.source_evidence
        validate_pcb_settings_candidate(
            self, _projection(source), _subject(source), _message(source)
        )


def pad_via_span_candidates(
    source: PcbGeometrySourceEvidence, requirements: PcbPadViaSpanMap
) -> tuple[PadViaSpanCandidate, ...]:
    """Project missing required spans in stable requirement order."""
    scan = PadViaSpanScan(source, requirements)
    result: list[PadViaSpanCandidate] = []
    for requirement, observed, valid in scan.missing:
        evidence = PadViaSpanEvidence(scan, requirement, observed, valid)
        result.append(
            PadViaSpanCandidate(
                RULE_ID,
                _subject(evidence),
                _message(evidence),
                _projection(evidence).evidence,
                evidence,
            )
        )
    return tuple(result)


def unavailable_pad_via_span_candidate(
    board: str, issue: str, board_hash: str | None
) -> UnavailablePcbGeometryCandidate:
    """Preserve missing native evidence for the configured span review."""
    return unavailable_pcb_via_candidate(RULE_ID, "span", board, issue, board_hash, "via")
