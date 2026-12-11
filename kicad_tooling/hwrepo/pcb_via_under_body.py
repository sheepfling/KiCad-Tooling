"""Conservative source-bound PCB screen for vias inside package-body hulls."""

from __future__ import annotations

from .design_lint_pcb_via_under_body_candidate_evidence import (
    PcbViaUnderBodyCandidate,
    PcbViaUnderBodyMissingOutlineEvidence,
    PcbViaUnderBodyOverlapEvidence,
    PcbViaUnderBodySourceScan,
    PcbViaUnderBodyUnavailableEvidence,
    matches_pcb_via_under_body_scope,
    missing_pcb_via_under_body_outline_issue,
    selected_pcb_via_under_body_outline,
)
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_via_under_body_geometry import circle_intersects_ring
from .pcb_via_under_body_models import PcbViaUnderBodyConfig


def pcb_via_under_body_unavailable_candidate(
    board_path: str,
    issue: str,
    board_sha256: str | None = None,
) -> PcbViaUnderBodyCandidate:
    """Keep missing native geometry visible instead of treating it as a clean scan."""
    source_evidence = PcbViaUnderBodyUnavailableEvidence(
        board_path=board_path,
        issue=issue,
        board_sha256=board_sha256,
    )
    return PcbViaUnderBodyCandidate.from_source_evidence(
        source_evidence,
        subject=f"{board_path}:native-geometry",
        message=(
            "Via-under-body screening is incomplete because source-bound native PCB geometry "
            "could not be captured."
        ),
    )


def pcb_via_under_body_candidates(
    snapshot: PcbConnectivitySnapshot,
    *,
    board_sha256: str,
    snapshot_sha256: str,
    config: PcbViaUnderBodyConfig | None = None,
) -> tuple[PcbViaUnderBodyCandidate, ...]:
    """Prompt review for vias overlapping scoped package Fab/courtyard hulls."""
    if board_sha256 != snapshot.board_sha256:
        raise ValueError("Via-under-body board hash must match its native snapshot")
    selected_config = config if config is not None else PcbViaUnderBodyConfig()
    source_scan = PcbViaUnderBodySourceScan(
        snapshot=snapshot,
        board_sha256=board_sha256,
        snapshot_sha256=snapshot_sha256,
        config=selected_config,
    )
    findings: list[PcbViaUnderBodyCandidate] = []
    for footprint in snapshot.footprints:
        if footprint.dnp or not matches_pcb_via_under_body_scope(
            footprint.footprint, footprint.reference, selected_config
        ):
            continue
        outline = selected_pcb_via_under_body_outline(snapshot, footprint, selected_config)
        if outline is None:
            source_evidence = PcbViaUnderBodyMissingOutlineEvidence(
                scan=source_scan,
                footprint=footprint,
                issue=missing_pcb_via_under_body_outline_issue(source_scan, footprint),
            )
            findings.append(
                PcbViaUnderBodyCandidate.from_source_evidence(
                    source_evidence,
                    subject=f"{footprint.reference}:body-outline",
                    message=(
                        "Body-overlap screening is incomplete because the selected footprint "
                        "has no usable Fab or courtyard hull evidence."
                    ),
                )
            )
            continue
        for via in snapshot.vias:
            if not any(
                circle_intersects_ring(via.x_nm, via.y_nm, via.diameter_nm // 2, ring)
                for ring in outline.outlines_nm
            ):
                continue
            source_evidence = PcbViaUnderBodyOverlapEvidence(
                scan=source_scan,
                footprint=footprint,
                outline=outline,
                via=via,
            )
            findings.append(
                PcbViaUnderBodyCandidate.from_source_evidence(
                    source_evidence,
                    subject=f"{footprint.reference}:via:{via.id}",
                    message=(
                        f"Via {via.id[:12]} overlaps the {outline.source} hull of "
                        f"{footprint.reference} ({footprint.footprint}); review its assembly, "
                        "inspection, and rework implications."
                    ),
                )
            )
    return tuple(sorted(findings, key=lambda item: item.subject.casefold()))
