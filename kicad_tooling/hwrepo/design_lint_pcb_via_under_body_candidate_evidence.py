"""Typed, revalidated source evidence for PCB via-under-body candidates."""

from __future__ import annotations

import fnmatch
import hashlib
import json
import re
from dataclasses import dataclass
from typing import TypeAlias

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .model_primitives import Digest
from .pcb_connectivity_observations import PcbFootprintPlacementObservation, PcbViaObservation
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_via_under_body_geometry import circle_intersects_ring
from .pcb_via_under_body_models import (
    PcbFootprintOutlineObservation,
    PcbViaUnderBodyConfig,
)

PCB_VIA_UNDER_BODY_RULE_ID: DesignLintRuleId = "pcb.via_under_body"


@dataclass(frozen=True, slots=True)
class PcbViaUnderBodySourceScan:
    """Exact board snapshot, captured snapshot identity, and rule scope."""

    snapshot: PcbConnectivitySnapshot
    board_sha256: Digest
    snapshot_sha256: Digest
    config: PcbViaUnderBodyConfig

    def __post_init__(self) -> None:
        if self.board_sha256 != self.snapshot.board_sha256:
            raise ValueError("Via-under-body board hash must match its native snapshot")
        if re.fullmatch(r"[a-f0-9]{64}", self.snapshot_sha256) is None:
            raise ValueError("Via-under-body snapshot hash must be a lowercase SHA-256 digest")

    @property
    def scope_config_sha256(self) -> Digest:
        """Stable digest for the exact project scope used by the scan."""
        payload = self.config.model_dump_json().encode("utf-8")
        return hashlib.sha256(payload).hexdigest()


@dataclass(frozen=True, slots=True)
class PcbViaUnderBodyUnavailableEvidence:
    """Source-bound explanation when native board geometry could not be captured."""

    board_path: str
    issue: str
    board_sha256: Digest | None = None

    def __post_init__(self) -> None:
        if not self.board_path.strip() or not self.issue.strip():
            raise ValueError("Via-under-body unavailability needs a board path and issue")
        if (
            self.board_sha256 is not None
            and re.fullmatch(r"[a-f0-9]{64}", self.board_sha256) is None
        ):
            raise ValueError("Via-under-body board hash must be a lowercase SHA-256 digest")


def matches_pcb_via_under_body_scope(
    footprint_name: str,
    reference: str,
    config: PcbViaUnderBodyConfig,
) -> bool:
    """Apply explicit reference overrides and footprint patterns in rule order."""
    reference_key = reference.casefold()
    if reference_key in {item.casefold() for item in config.exclude_references}:
        return False
    if reference_key in {item.casefold() for item in config.include_references}:
        return True
    return any(
        fnmatch.fnmatchcase(footprint_name.casefold(), pattern.casefold())
        for pattern in config.footprint_patterns
    )


def selected_pcb_via_under_body_outline(
    snapshot: PcbConnectivitySnapshot,
    footprint: PcbFootprintPlacementObservation,
    config: PcbViaUnderBodyConfig,
) -> PcbFootprintOutlineObservation | None:
    """Select the current Fab hull, or the configured courtyard fallback."""
    outlines = tuple(
        item
        for item in snapshot.footprint_outlines
        if item.reference.casefold() == footprint.reference.casefold()
    )
    fab = next((item for item in outlines if item.source == "fab"), None)
    courtyard = next((item for item in outlines if item.source == "courtyard"), None)
    return fab or (courtyard if config.fallback_to_courtyard else None)


def _validate_current_footprint(
    scan: PcbViaUnderBodySourceScan,
    footprint: PcbFootprintPlacementObservation,
) -> None:
    matches = tuple(
        item
        for item in scan.snapshot.footprints
        if item.reference.casefold() == footprint.reference.casefold()
    )
    if matches != (footprint,):
        raise ValueError("Via-under-body footprint must match the current native snapshot")
    if footprint.dnp:
        raise ValueError("Via-under-body evidence excludes DNP footprints")
    if not matches_pcb_via_under_body_scope(footprint.footprint, footprint.reference, scan.config):
        raise ValueError("Via-under-body footprint must match the captured project scope")


def missing_pcb_via_under_body_outline_issue(
    scan: PcbViaUnderBodySourceScan,
    footprint: PcbFootprintPlacementObservation,
) -> str:
    has_courtyard = any(
        item.reference.casefold() == footprint.reference.casefold() and item.source == "courtyard"
        for item in scan.snapshot.footprint_outlines
    )
    return (
        "no Fab hull and no enabled courtyard fallback"
        if not has_courtyard
        else "Fab hull absent and courtyard fallback disabled"
    )


@dataclass(frozen=True, slots=True)
class PcbViaUnderBodyMissingOutlineEvidence:
    """A scoped fitted footprint with no usable Fab or enabled courtyard hull."""

    scan: PcbViaUnderBodySourceScan
    footprint: PcbFootprintPlacementObservation
    issue: str

    def __post_init__(self) -> None:
        _validate_current_footprint(self.scan, self.footprint)
        if (
            selected_pcb_via_under_body_outline(
                self.scan.snapshot, self.footprint, self.scan.config
            )
            is not None
        ):
            raise ValueError("Via-under-body missing-outline evidence has a usable hull")
        if self.issue != missing_pcb_via_under_body_outline_issue(self.scan, self.footprint):
            raise ValueError("Via-under-body outline issue must match the captured source")


@dataclass(frozen=True, slots=True)
class PcbViaUnderBodyOverlapEvidence:
    """A captured via circle overlapping the selected native footprint hull."""

    scan: PcbViaUnderBodySourceScan
    footprint: PcbFootprintPlacementObservation
    outline: PcbFootprintOutlineObservation
    via: PcbViaObservation

    def __post_init__(self) -> None:
        _validate_current_footprint(self.scan, self.footprint)
        selected = selected_pcb_via_under_body_outline(
            self.scan.snapshot, self.footprint, self.scan.config
        )
        if selected != self.outline:
            raise ValueError("Via-under-body outline must match the selected native hull")
        vias = tuple(item for item in self.scan.snapshot.vias if item.id == self.via.id)
        if vias != (self.via,):
            raise ValueError("Via-under-body via must match the current native snapshot")
        if not any(
            circle_intersects_ring(
                self.via.x_nm,
                self.via.y_nm,
                self.via.diameter_nm // 2,
                ring,
            )
            for ring in self.outline.outlines_nm
        ):
            raise ValueError("Via-under-body via must overlap the selected native hull")


PcbViaUnderBodyCandidateSource: TypeAlias = (
    PcbViaUnderBodyUnavailableEvidence
    | PcbViaUnderBodyMissingOutlineEvidence
    | PcbViaUnderBodyOverlapEvidence
)


def project_pcb_via_under_body_candidate_evidence(
    source: PcbViaUnderBodyCandidateSource,
) -> CandidateEvidenceProjection:
    """Project the retained source variant into the established report fields."""
    if isinstance(source, PcbViaUnderBodyUnavailableEvidence):
        evidence: dict[str, tuple[str, ...]] = {
            "board_path": (source.board_path,),
            "issue": (source.issue,),
        }
        if source.board_sha256 is not None:
            evidence["board_sha256"] = (source.board_sha256,)
        return CandidateEvidenceProjection(rule_id=PCB_VIA_UNDER_BODY_RULE_ID, evidence=evidence)

    scan = source.scan
    evidence = {
        "board_sha256": (scan.board_sha256,),
        "snapshot_sha256": (scan.snapshot_sha256,),
        "probe_sha256": (scan.snapshot.probe_sha256,),
        "kicad_version": (scan.snapshot.kicad_version,),
        "image": (scan.snapshot.image,),
        "scope_config_sha256": (scan.scope_config_sha256,),
        "footprint_patterns": scan.config.footprint_patterns,
        "include_references": scan.config.include_references,
        "exclude_references": scan.config.exclude_references,
        "courtyard_fallback": (str(scan.config.fallback_to_courtyard).lower(),),
        "footprint_reference": (source.footprint.reference,),
        "footprint": (source.footprint.footprint,),
    }
    if isinstance(source, PcbViaUnderBodyMissingOutlineEvidence):
        evidence["issue"] = (source.issue,)
    else:
        outline_json = json.dumps(source.outline.outlines_nm, separators=(",", ":"))
        evidence.update(
            {
                "outline_source": (source.outline.source,),
                "outline_sha256": (hashlib.sha256(outline_json.encode("utf-8")).hexdigest(),),
                "via_id": (source.via.id,),
                "via_net": (source.via.net or "<unconnected>",),
                "via_position_nm": (f"{source.via.x_nm},{source.via.y_nm}",),
                "via_diameter_nm": (str(source.via.diameter_nm),),
            }
        )
    return CandidateEvidenceProjection(rule_id=PCB_VIA_UNDER_BODY_RULE_ID, evidence=evidence)


@dataclass(frozen=True, slots=True)
class PcbViaUnderBodyCandidate(Candidate):
    """Report candidate retaining its validated board, scope, and geometry source."""

    source_evidence: PcbViaUnderBodyCandidateSource

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: PcbViaUnderBodyCandidateSource,
        *,
        subject: str,
        message: str,
    ) -> PcbViaUnderBodyCandidate:
        projection = project_pcb_via_under_body_candidate_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_pcb_via_under_body_candidate_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Via-under-body candidate must match its typed source projection")
