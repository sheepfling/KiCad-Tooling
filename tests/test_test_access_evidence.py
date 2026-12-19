"""Native test-access evidence must match every current source identity."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence
from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.electrical_pcb_evidence import PcbEvidenceObserved
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.test_access import pcb_access_probe_request_set
from kicad_tooling.hwrepo.test_access_evidence import test_access_evidence_matches as matches
from tests.support import reference_root
from tests.test_test_access import probe_access_requirement, probe_access_snapshot

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.template_checkout,
]


@pytest.mark.parametrize(
    "fault",
    (
        "none",
        "board",
        "missing-board",
        "version",
        "image",
        "probe",
        "request",
        "command",
        "zones",
        "schema",
    ),
)
def test_probe_evidence_requires_current_source_and_tool(tmp_path: Path, fault: str) -> None:
    config = selected_config(reference_root(), "controller")
    board = tmp_path / "board.kicad_pcb"
    board.write_text("synthetic board")
    spec = probe_access_requirement(approach_side="front")
    requests = pcb_access_probe_request_set(spec)
    assert requests is not None

    import hashlib

    from kicad_tooling.hwrepo.contracts import model_json_bytes
    from kicad_tooling.hwrepo.pcb_return_path_capture import expected_probe_sha256

    request_hash = hashlib.sha256(model_json_bytes(requests)).hexdigest()
    command = CommandEvidence(
        argv=(
            "docker",
            "run",
            "--rm",
            "--platform",
            "linux/amd64",
            "--network",
            "none",
            "--read-only",
            "--tmpfs",
            "/tmp",
            "-v",
            "/synthetic:/work:ro",
            "-v",
            "/synthetic-output:/output:rw",
            "--entrypoint",
            "/usr/bin/python3",
            config.image,
            "-I",
            "-B",
            "/output/native_pcb_probe.py",
            "/work/" + Path(config.project).with_suffix(".kicad_pcb").as_posix(),
            "/output/snapshot.json",
            "/output/access-probe-requests.json",
        ),
        started_utc="2026-10-31T00:00:00Z",
        returncode=0,
    )
    snapshot = probe_access_snapshot(None, None, include_back=False).model_copy(
        update={
            "schema_version": "4",
            "board_sha256": digest(board),
            "kicad_version": config.kicad_version,
            "image": config.image,
            "probe_sha256": expected_probe_sha256(),
            "access_probe_requests_sha256": request_hash,
        }
    )
    if fault in {"board", "version", "image", "probe"}:
        field = {
            "board": "board_sha256",
            "version": "kicad_version",
            "image": "image",
            "probe": "probe_sha256",
        }[fault]
        snapshot = snapshot.model_copy(update={field: "wrong"})
    elif fault == "zones":
        snapshot = snapshot.model_copy(update={"zones_refilled": False})
    elif fault == "schema":
        snapshot = snapshot.model_copy(update={"schema_version": "2"})
    elif fault == "command":
        command = command.model_copy(update={"argv": ("wrong",)})
    elif fault == "request":
        request_hash = "d" * 64
        snapshot = snapshot.model_copy(update={"access_probe_requests_sha256": request_hash})
    evidence = PcbEvidenceObserved(
        project_id=config.project_id,
        command=command,
        snapshot=snapshot,
        access_probe_requests_sha256=request_hash,
    )
    if fault == "missing-board":
        board.unlink()
    assert matches(evidence, config, board, requests) is (fault == "none")
