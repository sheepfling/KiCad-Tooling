"""Source-bound synthetic receipts for PCB export lint regressions."""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

from mcp import Client

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable
from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence
from kicad_tooling.hwrepo.contract_coach import pinned_image
from kicad_tooling.hwrepo.contracts import parse_model_text, read_model, write_model
from kicad_tooling.hwrepo.electrical import bind_electrical_inputs, selected_config
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from kicad_tooling.hwrepo.electrical_report_models import ElectricalAnalysisReport
from kicad_tooling.hwrepo.evidence import (
    capture_source_state,
    digest,
    require_source_state_capture,
)
from kicad_tooling.hwrepo.exports import command_arguments
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.pcb_connectivity_observations import (
    PcbPadConnectivityObservation,
    PcbViaObservation,
)
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from kicad_tooling.hwrepo.pcb_connectivity_snapshot_io import write_pcb_connectivity_snapshot
from kicad_tooling.hwrepo.pcb_gerber_x2_review_models import PcbGerberX2ReviewReport
from kicad_tooling.hwrepo.pcb_return_path_capture import (
    capture_native_pcb_connectivity_result,
    native_probe_source,
)
from kicad_tooling.hwrepo.pcb_return_path_checks import pcb_return_path_checks
from kicad_tooling.hwrepo.pcb_return_path_models import (
    PcbReturnDomainRequirement,
    PcbReturnPathsAnalysis,
)
from kicad_tooling.hwrepo.project_configuration_sources import (
    capture_project_configuration_by_id,
)
from kicad_tooling.hwrepo.project_models import (
    ProjectManifest,
    ProjectTestContract,
    ReleaseExportSettings,
)
from kicad_tooling.hwrepo.release_export_contract import (
    required_release_export_artifacts,
    required_release_export_command_names,
    required_release_export_command_receipts,
)
from kicad_tooling.hwrepo.release_report_models import ReleaseExportReport

FIXTURE_ROOT = Path(__file__).parent / "fixtures" / "pcb-gerber-topology"
RETURN_FOOTPRINT = "Synthetic:ReturnContact"
_NOT_APPLICABLE = AnalysisNotApplicable(mode="not_applicable", reason="Synthetic test scope")


def declare_synthetic_release_settings(
    root: Path,
    *,
    gerber_layers: tuple[str, ...] = ("F.Cu", "B.Cu"),
) -> ReleaseExportSettings:
    """Add a source-authored release setting to the disposable project manifest."""
    manifest_path = root / "projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    settings = ReleaseExportSettings(
        gerber_layers=gerber_layers,
        supplier_formats=("ipcd356",),
    )
    write_model(manifest_path, manifest.model_copy(update={"release_exports": settings}))
    return settings


def declare_synthetic_return_requirements(
    root: Path,
    domains: tuple[PcbReturnDomainRequirement, ...],
) -> ElectricalAnalysisContract:
    """Write return requirements in the synthetic project's authored test inputs."""
    checks_path = root / "projects/controller/tests/contract.json"
    checks = read_model(checks_path, ProjectTestContract)
    write_model(checks_path, checks.model_copy(update={"electrical": "tests/electrical.json"}))
    requirements = ElectricalAnalysisContract(
        project_id="controller",
        ngspice_version="synthetic-not-run",
        grounding=_NOT_APPLICABLE,
        pcb_return_paths=PcbReturnPathsAnalysis(
            basis="Synthetic independently authored PCB return requirements",
            domains=domains,
        ),
        power=_NOT_APPLICABLE,
        high_frequency=_NOT_APPLICABLE,
    )
    write_model(root / "projects/controller/tests/electrical.json", requirements)
    return requirements


def commit_synthetic_checkout(root: Path) -> None:
    """Commit only the disposable synthetic project before capturing receipts."""
    commands = (
        ("git", "init", "--quiet", "--initial-branch=master", str(root)),
        ("git", "-C", str(root), "config", "user.name", "Synthetic Fixture"),
        ("git", "-C", str(root), "config", "user.email", "synthetic@example.invalid"),
        ("git", "-C", str(root), "add", "--all"),
        (
            "git",
            "-C",
            str(root),
            "-c",
            "commit.gpgsign=false",
            "commit",
            "--quiet",
            "-m",
            "Synthetic PCB export lint fixture",
        ),
    )
    for command in commands:
        result = subprocess.run(command, text=True, capture_output=True, check=False, timeout=30)
        if result.returncode != 0:
            raise AssertionError(result.stderr)


def run_pcb_export_lint_mcp(
    root: Path,
    export_receipt: str | None = None,
    electrical_receipt: str | None = None,
) -> PcbGerberX2ReviewReport:
    """Call the production MCP operation against a disposable source checkout."""

    async def inspect() -> PcbGerberX2ReviewReport:
        async with Client(create_server(root), mode="legacy") as client:
            arguments = {"project_id": "controller"}
            if export_receipt is not None:
                arguments["export_receipt"] = export_receipt
            if electrical_receipt is not None:
                arguments["electrical_receipt"] = electrical_receipt
            result = await client.call_tool("inspect_pcb_export_connectivity", arguments)
            if result.is_error:
                raise AssertionError(result.content)
            if result.structured_content is None:
                raise AssertionError("MCP response has no structured report")
            return PcbGerberX2ReviewReport.model_validate_json(
                json.dumps(result.structured_content)
            )

    return asyncio.run(inspect())


def run_pcb_export_lint_cli(
    base: Path,
    root: Path,
    export_receipt: str | None = None,
    electrical_receipt: str | None = None,
) -> tuple[int, PcbGerberX2ReviewReport]:
    """Run the isolated CLI entry point and parse its versioned report."""
    command = [
        sys.executable,
        "-I",
        "-B",
        "-m",
        "kicad_tooling",
        "pcb_export_lint",
        "--root",
        str(root),
        "--project",
        "controller",
    ]
    if export_receipt is not None:
        command.extend(("--export-receipt", export_receipt))
    if electrical_receipt is not None:
        command.extend(("--electrical-receipt", electrical_receipt))
    command.extend(("--format", "json"))
    result = subprocess.run(
        command,
        cwd=base,
        env=os.environ.copy(),
        text=True,
        capture_output=True,
        check=False,
        timeout=60,
    )
    if result.returncode not in {0, 1, 2}:
        raise AssertionError(result.stderr + result.stdout)
    return result.returncode, parse_model_text(result.stdout, PcbGerberX2ReviewReport)


def install_synthetic_release_receipt(
    root: Path,
    settings: ReleaseExportSettings,
    *,
    fault: bool,
) -> Path:
    """Create a hashed synthetic export receipt for the production verifier."""
    output = root / "build/release"
    for directory in ("assembly", "review", "fabrication"):
        (output / directory).mkdir(parents=True, exist_ok=True)

    fixture_artifacts = {
        "fabrication/controller-F_Cu.gbr": "synthetic-F_Cu.gbr",
        "fabrication/controller-B_Cu.gbr": (
            "fault-B_Cu-open.gbr" if fault else "synthetic-B_Cu.gbr"
        ),
        "fabrication/controller-PTH.drl": "synthetic-PTH.drl",
        "fabrication/controller-NPTH.drl": "synthetic-NPTH.drl",
        "fabrication/board.d356": "board.d356",
    }
    for destination, source in fixture_artifacts.items():
        shutil.copyfile(FIXTURE_ROOT / source, output / destination)

    for relative, content in {
        "assembly/positions.csv": b"Reference,Value\n",
        "assembly/bom.csv": b"Reference,Value\n",
        "assembly/purchasing-bom.csv": b"Reference,Value\n",
        "review/schematic.pdf": b"%PDF-1.4\nsynthetic\n",
        "review/pcb.pdf": b"%PDF-1.4\nsynthetic\n",
        "review/board-stats.json": b'{"synthetic": true}\n',
    }.items():
        (output / relative).write_bytes(content)

    configuration = capture_project_configuration_by_id(root, "controller")
    source = require_source_state_capture(
        capture_source_state(root),
        purpose="Synthetic release receipt requires clean committed source",
    )
    base = root / "projects/controller/kicad/controller.kicad_pro"
    generated = command_arguments(settings, base, output)
    commands: dict[str, CommandEvidence] = {}
    for name in required_release_export_command_names(settings):
        command = CommandEvidence(
            argv=("kicad-cli", *generated.get(name, (name,))),
            started_utc="2026-12-09T00:00:00Z",
            returncode=0,
            stdout="10.0.5" if name == "version" else "",
        )
        commands[name] = command
        write_model(output / f"{name}.command.json", command)

    artifact_names = set(required_release_export_artifacts(settings)) | set(fixture_artifacts)
    artifact_names.update(required_release_export_command_receipts(commands))
    report = ReleaseExportReport(
        project_id="controller",
        source=source,
        project_configuration_identity=configuration.identity,
        toolchain_id=configuration.identity.toolchain_id,
        settings=settings,
        commands=commands,
        artifacts_sha256={name: digest(output / name) for name in sorted(artifact_names)},
        status="PASS",
    )
    receipt = output / "exports.json"
    write_model(receipt, report)
    return receipt


def _synthetic_native_snapshot(
    root: Path,
    receipt_directory: Path,
    return_paths: PcbReturnPathsAnalysis,
) -> tuple[PcbConnectivitySnapshot, CommandEvidence]:
    config = selected_config(root, "controller")
    board = root / Path(config.project).with_suffix(".kicad_pcb")
    probe_path = receipt_directory / "native_pcb_probe.py"
    probe_path.write_text(native_probe_source(), encoding="utf-8")
    board_argument = "/work/" + Path(config.project).with_suffix(".kicad_pcb").as_posix()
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
            f"{root.resolve()}:/work:ro",
            "-v",
            f"{receipt_directory.resolve()}:/output:rw",
            "-w",
            "/work",
            "--entrypoint",
            "/usr/bin/python3",
            pinned_image(config.image),
            "-I",
            "-B",
            "/output/native_pcb_probe.py",
            board_argument,
            "/output/snapshot.json",
        ),
        started_utc="2026-12-09T00:00:00Z",
        returncode=0,
    )
    group_a = ("J1.1", "J2.1")
    group_b = ("J3.1", "J4.1", "J5.1", "J6.1")
    pads = tuple(
        PcbPadConnectivityObservation(
            pad=pad,
            net="RETURN_A",
            footprint=RETURN_FOOTPRINT,
            dnp=False,
            connected_pads=group_a,
            connected_zones=(),
            connected_islands=(),
        )
        for pad in group_a
    ) + tuple(
        PcbPadConnectivityObservation(
            pad=pad,
            net="RETURN_B",
            footprint=(RETURN_FOOTPRINT if pad in group_b[:2] else "Synthetic:ReturnThroughHole"),
            dnp=False,
            connected_pads=group_b,
            connected_zones=(),
            connected_islands=(),
        )
        for pad in group_b
    )
    snapshot = PcbConnectivitySnapshot(
        schema_version="2",
        board_sha256=digest(board),
        kicad_version=config.kicad_version,
        image=pinned_image(config.image),
        probe_sha256=digest(probe_path),
        zones_refilled=True,
        pads=pads,
        net_ties=(),
        zones=(),
        vias=tuple(
            PcbViaObservation(
                id=sha256(f"{digest(board)}:{x_mm}".encode("ascii")).hexdigest(),
                net="RETURN_A",
                x_nm=x_mm * 1_000_000,
                y_nm=10_000_000,
                start_layer="F.Cu",
                end_layer="B.Cu",
                diameter_nm=600_000,
                drill_nm=300_000,
                kind="through",
                multiplicity=1,
            )
            for x_mm in (12, 18)
        ),
        copper_layers=("F.Cu", "B.Cu"),
    )
    write_model(receipt_directory / "snapshot.json", snapshot)
    write_model(receipt_directory / "native.command.json", command)
    checks = pcb_return_path_checks(
        return_paths,
        snapshot,
        board_sha256=digest(board),
        kicad_version=config.kicad_version,
        image=config.image,
        probe_sha256=digest(probe_path),
    )
    if any(item.status != "PASS" for item in checks):
        raise ValueError("Synthetic PCB return snapshot does not satisfy its authored control")
    return snapshot, command


def install_synthetic_electrical_receipt(
    root: Path,
    contract: ElectricalAnalysisContract,
    *,
    capture_native: bool = False,
) -> Path:
    """Create current, hash-bound requirements and native PCB evidence artifacts."""
    output = root / "build/electrical"
    output.mkdir(parents=True)
    native_directory = output / "pcb-connectivity"
    requirements_path = output / "requirements.json"
    write_model(requirements_path, contract)
    if not isinstance(contract.pcb_return_paths, PcbReturnPathsAnalysis):
        raise TypeError("Synthetic electrical receipt needs explicit PCB return requirements")

    if capture_native:
        native = capture_native_pcb_connectivity_result(
            root,
            selected_config(root, contract.project_id),
            native_directory,
        )
        if native.command.returncode != 0 or native.command.error is not None:
            raise RuntimeError(
                f"Pinned native PCB probe failed: {native.command.stderr or native.command.error}"
            )
        if native.snapshot is None:
            raise RuntimeError("Pinned native PCB probe did not produce a snapshot")
        snapshot, command = native.snapshot, native.command
        write_pcb_connectivity_snapshot(native_directory / "snapshot.json", snapshot)
    else:
        native_directory.mkdir()
        snapshot, command = _synthetic_native_snapshot(
            root,
            native_directory,
            contract.pcb_return_paths,
        )
    configuration = capture_project_configuration_by_id(root, contract.project_id)
    config = configuration.config
    source = require_source_state_capture(
        capture_source_state(root),
        purpose="Synthetic electrical receipt requires clean committed source",
    )
    inputs = bind_electrical_inputs(root, config, contract)
    checks = pcb_return_path_checks(
        contract.pcb_return_paths,
        snapshot,
        board_sha256=snapshot.board_sha256,
        kicad_version=snapshot.kicad_version,
        image=config.image,
        probe_sha256=snapshot.probe_sha256,
    )
    report = ElectricalAnalysisReport(
        schema_version="2",
        project_id=contract.project_id,
        source=source,
        project_configuration_identity=configuration.identity,
        status="FAIL" if any(item.status == "FAIL" for item in checks) else "PASS",
        run_directory=str(output),
        repository_receipt_directory=output.relative_to(root).as_posix(),
        input_sha256=dict(inputs.all_sha256),
        artifacts_sha256={
            "requirements.json": digest(requirements_path),
            "pcb-connectivity/native_pcb_probe.py": digest(
                native_directory / "native_pcb_probe.py"
            ),
            "pcb-connectivity/snapshot.json": digest(native_directory / "snapshot.json"),
            "pcb-connectivity/native.command.json": digest(
                native_directory / "native.command.json"
            ),
        },
        commands={"pcb-connectivity": command},
        checks=checks,
    )
    receipt = output / "electrical.json"
    write_model(receipt, report)
    return receipt
