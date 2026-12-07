"""Review exact native via-drill overlap with fitted outer-layer SMD pads."""

from __future__ import annotations

from pathlib import Path

from .design_lint_pcb_coverage_common import PcbGeometrySourceEvidence
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .project_models import ProjectConfig
from .source_state_models import SourceHashInventory

RULE_ID: DesignLintRuleId = "pcb.via_pad_overlap_review"
SUPPORTED_KICAD_VERSIONS = frozenset({"10.0.0", "10.0.5"})


def pcb_via_pad_overlap_candidates(
    evidence: PcbGeometrySourceEvidence,
    netlist_sha256: str,
) -> tuple[Candidate, ...]:
    """Emit a source-bound REVIEW for each measured native SMD-pad drill overlap."""
    snapshot = evidence.snapshot
    if snapshot.kicad_version not in SUPPORTED_KICAD_VERSIONS:
        return (
            _unavailable_candidate(
                board_path=evidence.board_path,
                board_sha256=evidence.board_sha256,
                kicad_version=snapshot.kicad_version,
                image=snapshot.image,
                issue=(
                    "via-pad overlap has only been validated on KiCad 10.0.0 and 10.0.5; "
                    f"observed {snapshot.kicad_version}"
                ),
            ),
        )

    return tuple(
        Candidate(
            rule_id=RULE_ID,
            subject=f"{item.pad} via {item.via_id[:12]} on {item.layer}",
            message=(
                "The native via drill overlaps fitted SMD pad copper; review via filling, "
                "capping, tenting, and assembly intent. The overlap alone does not establish "
                "a fabrication defect."
            ),
            evidence={
                "pad": (item.pad,),
                "via_id": (item.via_id,),
                "layer": (item.layer,),
                "pad_net": (item.pad_net or "<unconnected>",),
                "via_net": (item.via_net or "<unconnected>",),
                "via_tented_on_layer": (str(item.via_tented_on_layer).lower(),),
                "board_path": (evidence.board_path,),
                "board_sha256": (evidence.board_sha256,),
                "snapshot_path": (evidence.snapshot_relative_path,),
                "snapshot_sha256": (evidence.snapshot_sha256,),
                "probe_sha256": (evidence.probe_sha256,),
                "kicad_version": (snapshot.kicad_version,),
                "image": (snapshot.image,),
                "netlist_sha256": (netlist_sha256,),
                "predicate_scope": (
                    (
                        "exact native via drill shape collision with fitted SMD pad effective "
                        "copper shape on a shared F.Cu or B.Cu layer"
                    ),
                ),
            },
        )
        for item in sorted(
            snapshot.via_pad_overlaps,
            key=lambda row: (row.via_id, row.pad.casefold(), row.layer.casefold()),
        )
    )


def unavailable_via_pad_overlap_candidates(
    config: ProjectConfig,
    source_hashes: SourceHashInventory,
    issue: str,
) -> tuple[Candidate, ...]:
    """Report incomplete evidence when enabled native geometry capture fails."""
    board_path = Path(config.project).with_suffix(".kicad_pcb").as_posix()
    return (
        _unavailable_candidate(
            board_path=board_path,
            board_sha256=source_hashes.get(board_path, "<unavailable>"),
            kicad_version=config.kicad_version,
            image=config.image,
            issue=issue,
        ),
    )


def _unavailable_candidate(
    *,
    board_path: str,
    board_sha256: str,
    kicad_version: str,
    image: str,
    issue: str,
) -> Candidate:
    return Candidate(
        rule_id=RULE_ID,
        subject="via-pad overlap review evidence",
        message=f"Via-pad overlap review is incomplete: {issue}.",
        evidence={
            "coverage_status": ("INCOMPLETE",),
            "issue": (issue,),
            "board_path": (board_path,),
            "board_sha256": (board_sha256,),
            "kicad_version": (kicad_version,),
            "image": (image,),
        },
    )
