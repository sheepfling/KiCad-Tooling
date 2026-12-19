"""Replay opt-in test-access copper against retained native evidence."""

import json
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import pytest

from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence
from kicad_tooling.hwrepo.contracts import read_model, repo_path, write_model
from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.electrical_runner import analyze
from kicad_tooling.hwrepo.evidence import digest, source_state
from kicad_tooling.hwrepo.models import ValidationSummary
from kicad_tooling.hwrepo.pcb_return_path_capture import (
    NativePcbConnectivityCapture,
    native_probe_source,
)
from kicad_tooling.hwrepo.pcb_test_access_models import (
    PcbAccessAnalysis,
    RequiredTestAccess,
)
from kicad_tooling.hwrepo.pcb_test_access_models import (
    TestAccessAnalysis as AccessAnalysis,
)
from kicad_tooling.hwrepo.pcb_test_access_models import (
    TestAccessCopperTarget as CopperTarget,
)
from kicad_tooling.hwrepo.pcb_test_access_models import (
    TestAccessEndpointRequirement as Endpoint,
)
from kicad_tooling.hwrepo.project_source_hashes import hash_project_sources
from kicad_tooling.hwrepo.releasing import reference
from tests.design_lint_fixtures.pcb_return_paths import pad
from tests.electrical_evidence_support import ElectricalEvidenceWorkspace
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _workspace_fixture,  # noqa: F401
)
from tests.electrical_simulation_support import ISLAND, NA, PROJECT
from tests.power_copper_snapshot_support import power_copper_snapshot

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.template_checkout,
]


def test_access_copper_is_recomputed_from_retained_native_evidence(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    workspace = electrical_evidence_workspace
    fixture = Path(__file__).parent / "fixtures/power-path-copper"
    config = selected_config(workspace.root, PROJECT)
    board = repo_path(workspace.root, config.project).with_suffix(".kicad_pcb")
    shutil.copyfile(fixture / "control.kicad_pcb", board)
    access = AccessAnalysis(
        basis="Synthetic load service access",
        pcb_accessibility=PcbAccessAnalysis(basis="Synthetic board access"),
        decisions=(
            RequiredTestAccess(
                mode="required",
                id="load",
                basis="Synthetic measurement",
                net="VLOAD",
                endpoints=(
                    Endpoint(
                        kind="test_point",
                        reference="FB1",
                        symbol="Device:FerriteBead",
                        footprint="Synthetic:0603",
                        pin="FB1.2",
                        electrical_type="passive",
                        copper_target=CopperTarget(
                            pin="U1.3", symbol="Synthetic:Controller", footprint="Synthetic:QFN"
                        ),
                    ),
                ),
            ),
        ),
    )
    contract = workspace.root / ISLAND / "tests/electrical.json"
    write_model(
        contract,
        workspace.contract.model_copy(
            update={
                "grounding": NA,
                "power": NA,
                "high_frequency": NA,
                "test_access": access,
            }
        ),
    )
    for args in (
        ("add", "--all"),
        (
            "-c",
            "user.name=Synthetic fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "commit",
            "-qm",
            "Synthetic access copper",
        ),
    ):
        subprocess.run(("git", "-C", str(workspace.root), *args), check=True, capture_output=True)
    workspace.source = source_state(workspace.root)
    native = workspace.root / "build/native/controller"
    netlist = native / "netlist.xml"
    shutil.copyfile(fixture / "netlist.xml", netlist)
    summary = read_model(native / "summary.json", ValidationSummary)
    hashes = hash_project_sources(workspace.root, config.source_roots)
    write_model(
        native / "summary.json",
        summary.model_copy(
            update={
                "checked_commit": workspace.source.commit,
                "source": workspace.source,
                "checks": {
                    **summary.checks,
                    **{
                        key: summary.checks[key].model_copy(update={"source_hashes": hashes})
                        for key in ("source_scope", "source_unchanged")
                    },
                },
                "artifacts_sha256": {**summary.artifacts_sha256, "netlist.xml": digest(netlist)},
            }
        ),
    )
    workspace.native = reference(workspace.root, native / "summary.json")
    workspace.output = workspace.root / "build/electrical/access-copper"

    def capture(root, selected, output):
        output.mkdir(parents=True)
        (output / "native_pcb_probe.py").write_bytes(native_probe_source().encode())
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
                f"{root}:/work:ro",
                "-v",
                f"{output}:/output:rw",
                "--entrypoint",
                "/usr/bin/python3",
                selected.image,
                "-I",
                "-B",
                "/output/native_pcb_probe.py",
                "/work/" + Path(selected.project).with_suffix(".kicad_pcb").as_posix(),
                "/output/snapshot.json",
            ),
            started_utc=datetime.now(UTC).isoformat(),
            returncode=0,
        )
        write_model(output / "native.command.json", command)
        pads = (
            pad("FB1.2", "VLOAD", footprint="Synthetic:0603", connected=("FB1.2", "U1.3")),
            pad("U1.3", "VLOAD", footprint="Synthetic:QFN", connected=("FB1.2", "U1.3")),
        )
        snapshot = power_copper_snapshot(pads).model_copy(
            update={
                "board_sha256": digest(board),
                "kicad_version": selected.kicad_version,
                "image": selected.image,
                "probe_sha256": digest(output / "native_pcb_probe.py"),
            }
        )
        return NativePcbConnectivityCapture(command=command, snapshot=snapshot)

    with patch(
        "kicad_tooling.hwrepo.electrical_runner.capture_native_pcb_connectivity_result",
        side_effect=capture,
    ):
        report = analyze(
            workspace.root, PROJECT, workspace.output, native_summary=native / "summary.json"
        )
    assert report.status == "PASS", [
        row for row in report.checks if row.status in {"FAIL", "NOT_RUN"}
    ]
    workspace.path = workspace.output / "electrical.json"
    workspace.verify()
    snapshot_path = workspace.output / "pcb-connectivity/snapshot.json"
    saved_snapshot, saved_report = snapshot_path.read_bytes(), workspace.path.read_bytes()
    changed = json.loads(saved_snapshot)
    for item in changed["pads"]:
        item["connected_pads"] = [item["pad"]]
    snapshot_path.write_text(json.dumps(changed), encoding="utf-8")
    receipt = json.loads(saved_report)
    receipt["artifacts_sha256"]["pcb-connectivity/snapshot.json"] = digest(snapshot_path)
    workspace.path.write_text(json.dumps(receipt), encoding="utf-8")
    try:
        with pytest.raises(ValueError, match="Retained electrical checks fail or omit"):
            workspace.verify()
    finally:
        snapshot_path.write_bytes(saved_snapshot)
        workspace.path.write_bytes(saved_report)
    workspace.verify()
