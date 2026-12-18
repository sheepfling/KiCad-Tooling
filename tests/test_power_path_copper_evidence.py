"""Electrical analysis and release replay retain mapped copper evidence."""

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import pytest

from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence
from kicad_tooling.hwrepo.contracts import read_model, repo_path, write_model
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.electrical_runner import analyze
from kicad_tooling.hwrepo.evidence import digest, source_state
from kicad_tooling.hwrepo.models import ValidationSummary
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from kicad_tooling.hwrepo.pcb_return_path_capture import (
    NativePcbConnectivityCapture,
    native_probe_source,
)
from kicad_tooling.hwrepo.power_connectivity_models import (
    PowerConnectivityAnalysis,
    PowerConnectivityRailRequirement,
    PowerLoadConnectivityRequirement,
    PowerPinEndpointRequirement,
    PowerSourceGroupRequirement,
)
from kicad_tooling.hwrepo.project_models import ProjectConfig, ProjectTestContract
from kicad_tooling.hwrepo.project_source_hashes import hash_project_sources
from kicad_tooling.hwrepo.releasing import reference
from tests.design_lint_fixtures.pcb_return_paths import pad
from tests.design_lint_fixtures.power_paths import power_path_map
from tests.electrical_evidence_support import ElectricalEvidenceWorkspace
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401  # pyright: ignore[reportUnusedImport]
)
from tests.electrical_simulation_support import ISLAND, NA, PROJECT
from tests.power_copper_snapshot_support import power_copper_snapshot as snapshot

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.pcb_lint,
    pytest.mark.template_checkout,
]


def test_power_copper_receipt_replays_native_spans(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    workspace = electrical_evidence_workspace
    config = selected_config(workspace.root, PROJECT)
    fixture = Path(__file__).parent / "fixtures/power-path-copper"
    board = repo_path(workspace.root, config.project).with_suffix(".kicad_pcb")
    board.write_bytes((fixture / "control.kicad_pcb").read_bytes())
    contract_path = workspace.root / ISLAND / "tests/contract.json"
    contract_path_value = read_model(contract_path, ProjectTestContract)
    mapping = power_path_map()
    mapping = mapping.model_copy(
        update={"paths": (mapping.paths[0].model_copy(update={"require_pcb_copper": True}),)}
    )
    write_model(
        contract_path,
        contract_path_value.model_copy(
            update={"design_lint": DesignLintPolicy(power_path_map=mapping)}
        ),
    )
    direct = PowerConnectivityAnalysis(
        basis="Synthetic direct output",
        rails=(
            PowerConnectivityRailRequirement(
                id="output",
                basis="Synthetic output copper",
                net="VLOAD",
                require_pcb_copper=True,
                source_groups=(
                    PowerSourceGroupRequirement(
                        id="bead",
                        basis="Bead output",
                        selection="all",
                        endpoints=(
                            PowerPinEndpointRequirement(
                                id="bead",
                                reference="FB1",
                                symbol="Device:FerriteBead",
                                footprint="Synthetic:0603",
                                pins=("FB1.2",),
                            ),
                        ),
                    ),
                ),
                loads=(
                    PowerLoadConnectivityRequirement(
                        id="controller",
                        basis="Controller input",
                        endpoints=(
                            PowerPinEndpointRequirement(
                                id="controller",
                                reference="U1",
                                symbol="Synthetic:Controller",
                                footprint="Synthetic:QFN",
                                pins=("U1.3",),
                            ),
                        ),
                    ),
                ),
            ),
        ),
    )
    electrical_path = workspace.root / ISLAND / "tests/electrical.json"
    write_model(
        electrical_path,
        workspace.contract.model_copy(
            update={
                "grounding": NA,
                "power": NA,
                "high_frequency": NA,
                "test_access": NA,
                "power_connectivity": direct,
            }
        ),
    )
    subprocess.run(
        ("git", "-C", str(workspace.root), "add", "--all"), check=True, capture_output=True
    )
    subprocess.run(
        (
            "git",
            "-C",
            str(workspace.root),
            "-c",
            "user.name=Synthetic fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "commit",
            "-qm",
            "Synthetic copper requirements",
        ),
        check=True,
        capture_output=True,
    )
    workspace.source = source_state(workspace.root)
    config = selected_config(workspace.root, PROJECT)
    native = workspace.root / "build/native/controller"
    netlist = native / "netlist.xml"
    netlist.write_bytes((fixture / "netlist.xml").read_bytes())
    assert read_netlist(netlist).components
    summary = read_model(native / "summary.json", ValidationSummary)
    current = hash_project_sources(workspace.root, config.source_roots)
    write_model(
        native / "summary.json",
        summary.model_copy(
            update={
                "checks": {
                    **summary.checks,
                    **{
                        key: summary.checks[key].model_copy(update={"source_hashes": current})
                        for key in ("source_scope", "source_unchanged")
                    },
                },
                "artifacts_sha256": {**summary.artifacts_sha256, "netlist.xml": digest(netlist)},
            }
        ),
    )
    workspace.native = reference(workspace.root, native / "summary.json")
    workspace.output = workspace.root / "build/electrical/power-copper"

    def capture(_root: Path, selected: ProjectConfig, output: Path) -> NativePcbConnectivityCapture:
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
                "/tmp:rw,nosuid,nodev,size=64m",
                "-v",
                f"{_root}:/work:ro",
                "-v",
                f"{output}:/output:rw",
                "-w",
                "/work",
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
            pad("J1.1", "VIN", connected=("J1.1", "FB1.1"), footprint="Synthetic:Conn2"),
            pad("FB1.1", "VIN", connected=("J1.1", "FB1.1"), footprint="Synthetic:0603"),
            pad("FB1.2", "VLOAD", connected=("FB1.2", "U1.3"), footprint="Synthetic:0603"),
            pad("U1.3", "VLOAD", connected=("FB1.2", "U1.3"), footprint="Synthetic:QFN"),
        )
        evidence = snapshot(pads).model_copy(
            update={
                "board_sha256": digest(board),
                "kicad_version": selected.kicad_version,
                "image": selected.image,
                "probe_sha256": digest(output / "native_pcb_probe.py"),
            }
        )
        return NativePcbConnectivityCapture(command=command, snapshot=evidence)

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
    from tests.electrical_evidence_support import reject_omitted_electrical_checks

    reject_omitted_electrical_checks(
        workspace,
        ("power-path-copper/input-to-controller/span/0", "power-connectivity-copper/output"),
    )

    snapshot_path = workspace.output / "pcb-connectivity/snapshot.json"
    report_path = workspace.path
    saved_snapshot = snapshot_path.read_bytes()
    saved_report = report_path.read_bytes()
    for mutation in ("open", "version", "probe"):
        changed = json.loads(saved_snapshot)
        if mutation == "open":
            for item in changed["pads"]:
                item["connected_pads"] = [item["pad"]]
        elif mutation == "version":
            changed["kicad_version"] = "10.0.99"
        else:
            changed["probe_sha256"] = "d" * 64
        snapshot_path.write_text(json.dumps(changed), encoding="utf-8")
        changed_report = json.loads(saved_report)
        changed_report["artifacts_sha256"]["pcb-connectivity/snapshot.json"] = digest(snapshot_path)
        report_path.write_text(json.dumps(changed_report), encoding="utf-8")
        try:
            with pytest.raises(
                ValueError, match="Retained electrical checks fail or omit|version or probe source"
            ):
                workspace.verify()
        finally:
            snapshot_path.write_bytes(saved_snapshot)
            report_path.write_bytes(saved_report)
    workspace.verify()
