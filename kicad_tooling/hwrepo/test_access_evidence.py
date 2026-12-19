"""Validate source identities before using native test-access geometry."""

from __future__ import annotations

import hashlib
from pathlib import Path

from .contract_coach import pinned_image
from .contracts import model_json_bytes
from .electrical_pcb_evidence import PcbEvidenceObserved
from .evidence import digest
from .pcb_return_path_capture import expected_probe_sha256, native_pcb_command_matches
from .pcb_test_access_models import PcbAccessProbeRequestSet
from .project_models import ProjectConfig


def test_access_evidence_matches(
    evidence: PcbEvidenceObserved,
    config: ProjectConfig,
    board_path: Path,
    requests: PcbAccessProbeRequestSet,
) -> bool:
    """Require the current board, native toolchain and exact authored probe requests."""
    request_hash = hashlib.sha256(model_json_bytes(requests)).hexdigest()
    try:
        image = pinned_image(config.image)
        board_hash = digest(board_path)
    except (OSError, ValueError):
        return False
    snapshot = evidence.snapshot
    return (
        evidence.project_id == config.project_id
        and evidence.access_probe_requests_sha256 == request_hash
        and evidence.snapshot.access_probe_requests_sha256 == request_hash
        and native_pcb_command_matches(evidence.command, config, access_probes=True)
        and int(snapshot.schema_version) >= 4
        and snapshot.board_sha256 == board_hash
        and snapshot.kicad_version == config.kicad_version
        and config.kicad_version.startswith("10.")
        and snapshot.image == image
        and snapshot.probe_sha256 == expected_probe_sha256()
        and snapshot.zones_refilled
    )
