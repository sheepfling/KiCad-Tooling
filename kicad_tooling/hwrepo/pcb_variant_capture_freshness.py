"""Capture and verify named-variant probe and export artifacts."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from .contracts import parse_model_text, read_regular_bytes
from .evidence import digest, digest_bytes
from .native_netlist_evidence import native_netlist_capture_matches
from .native_netlist_evidence_models import NativeNetlistObservation
from .pcb_component_inventory_models import (
    PcbVariantCommandReportArtifact,
    PcbVariantPopulationEvidence,
    PcbVariantProbeArtifact,
    PcbVariantProbeReceipt,
    PcbVariantProbeSnapshot,
)
from .pcb_variant_position_export import position_exports_match


@dataclass(frozen=True, slots=True)
class PcbVariantProbeSnapshotCapture:
    """Presence response bytes and identity, including malformed responses."""

    artifact: PcbVariantProbeArtifact
    snapshot: PcbVariantProbeSnapshot | None
    issue: str | None = None


def capture_variant_probe_snapshot(
    root: Path,
    path: Path,
) -> PcbVariantProbeSnapshotCapture:
    """Retain one stable response identity before validating its typed content."""
    content = read_regular_bytes(path).content
    artifact = PcbVariantProbeArtifact(
        path=path.relative_to(root).as_posix(),
        sha256=digest_bytes(content),
    )
    try:
        snapshot = parse_model_text(content.decode("utf-8"), PcbVariantProbeSnapshot)
    except (UnicodeError, TypeError, ValueError) as exc:
        return PcbVariantProbeSnapshotCapture(
            artifact=artifact,
            snapshot=None,
            issue=f"Native PCB variant presence snapshot is malformed: {exc}",
        )
    return PcbVariantProbeSnapshotCapture(artifact=artifact, snapshot=snapshot)


def verify_variant_capture_outputs(
    root: Path,
    probe_receipt: PcbVariantProbeReceipt,
    netlist_observations: Iterable[NativeNetlistObservation],
    evidence: Iterable[PcbVariantPopulationEvidence],
) -> None:
    """Require every retained native output to match its captured identity."""
    evidence_rows = tuple(evidence)
    if not all(
        native_netlist_capture_matches(observation.capture) for observation in netlist_observations
    ):
        raise ValueError("Variant netlist changed during population capture")
    if not position_exports_match(
        root,
        (artifact for item in evidence_rows for artifact in item.position_export_artifacts),
    ):
        raise ValueError("Variant position export changed during population capture")
    if not all(
        _artifact_matches(root, artifact)
        for item in evidence_rows
        for artifact in item.command_report_artifacts
    ):
        raise ValueError("Variant command report changed during population capture")
    if probe_receipt.command is None or not _artifact_matches(root, probe_receipt.command):
        raise ValueError("Variant command report changed during population capture")
    probe_artifacts = (probe_receipt.probe, probe_receipt.request, probe_receipt.snapshot)
    if any(artifact is None for artifact in probe_artifacts):
        raise ValueError("Variant probe capture is missing an artifact identity")
    probe, request, snapshot = probe_artifacts
    assert probe is not None and request is not None and snapshot is not None
    if probe_receipt.request_sha256_before_execution != request.sha256:
        raise ValueError("Variant probe request identity differs from its pre-execution capture")
    if not all(_artifact_matches(root, artifact) for artifact in (probe, request, snapshot)):
        raise ValueError("Variant probe artifact changed during population capture")


def _artifact_matches(
    root: Path,
    artifact: PcbVariantProbeArtifact | PcbVariantCommandReportArtifact,
) -> bool:
    try:
        return digest(root / artifact.path) == artifact.sha256
    except (OSError, ValueError):
        return False
