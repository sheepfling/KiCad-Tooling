"""Source-bound tests for copper, drill, and IPC-D-356 release artifacts."""

from __future__ import annotations

import shutil
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.exports import command_arguments
from kicad_tooling.hwrepo.pcb_gerber_x2_feature_geometry import IncompleteGerberEvidence
from kicad_tooling.hwrepo.pcb_gerber_x2_models import PcbGerberX2NetTieAuthorization
from kicad_tooling.hwrepo.pcb_gerber_x2_release_inputs import (
    _bind_verified_report,
    capture_current_pcb_gerber_x2_release_inputs,
)
from kicad_tooling.hwrepo.project_configuration_identity_models import (
    ProjectConfigurationFileIdentity,
    ProjectConfigurationIdentity,
)
from kicad_tooling.hwrepo.project_models import ProjectConfig, ReleaseExportSettings
from kicad_tooling.hwrepo.release_export_contract import (
    required_release_export_artifacts,
    required_release_export_command_names,
    required_release_export_command_receipts,
)
from kicad_tooling.hwrepo.release_report_models import ReleaseExportReport
from kicad_tooling.hwrepo.source_state_models import SourceState

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]

FIXTURE_ROOT = Path(__file__).parent / "fixtures" / "pcb-gerber-release"
COMMIT = "a" * 40
REPORT_SHA = "b" * 64
BOARD_SHA = "cbba57f3ff042659b585ce442eadafad10e7901e2350a18d6f34dfd1210f548a"


def _identity() -> ProjectConfigurationIdentity:
    return ProjectConfigurationIdentity(
        project_id="synthetic",
        toolchain_id="kicad-10",
        project_manifest=ProjectConfigurationFileIdentity(
            path="projects/synthetic/project.json", sha256="1" * 64
        ),
        checks_contract=ProjectConfigurationFileIdentity(
            path="projects/synthetic/tests/contract.json", sha256="2" * 64
        ),
        toolchains_catalog=ProjectConfigurationFileIdentity(
            path="config/toolchains.json", sha256="3" * 64
        ),
    )


def _authorization() -> PcbGerberX2NetTieAuthorization:
    return PcbGerberX2NetTieAuthorization(
        project_id="synthetic",
        toolchain_id="kicad-10",
        source_commit=COMMIT,
        project_configuration_identity=_identity(),
        requirements_sha256="d" * 64,
        board_sha256=BOARD_SHA,
        native_snapshot_sha256="e" * 64,
        native_command_sha256="f" * 64,
        probe_sha256="9" * 64,
        kicad_version="10.0.5",
        image="registry.example/ki:10.0.5@sha256:" + "8" * 64,
        copper_layers=("F.Cu", "B.Cu"),
        authorized_pad_pairs=(("NT1.1", "NT1.2"),),
        authorized_pad_nets=(("NT1.1", "RETURN_A"), ("NT1.2", "RETURN_B")),
    )


def _report(root: Path, output: Path) -> ReleaseExportReport:
    settings = ReleaseExportSettings(
        gerber_layers=("F.Cu", "B.Cu"),
        supplier_formats=("ipcd356",),
    )
    base = root / "projects/synthetic/nettie-synthetic.kicad_pro"
    generated = command_arguments(settings, base, output, None)
    command_receipts = {
        name: CommandEvidence(
            argv=("kicad-cli", *generated[name]) if name in generated else ("kicad-cli", name),
            started_utc="2026-12-09T00:00:00Z",
            returncode=0,
            stdout="10.0.5" if name == "version" else "",
        )
        for name in required_release_export_command_names(settings)
    }
    artifact_hashes = {name: "a" * 64 for name in required_release_export_artifacts(settings)}
    artifact_hashes.update(
        {name: "d" * 64 for name in required_release_export_command_receipts(command_receipts)}
    )
    for name in (
        "nettie-synthetic-F_Cu.gbr",
        "nettie-synthetic-B_Cu.gbr",
        "nettie-synthetic-PTH.drl",
        "nettie-synthetic-NPTH.drl",
        "board.d356",
    ):
        artifact_hashes[f"fabrication/{name}"] = digest(output / "fabrication" / name)
    return ReleaseExportReport(
        project_id="synthetic",
        source=SourceState(commit=COMMIT, clean=True),
        project_configuration_identity=_identity(),
        toolchain_id="kicad-10",
        settings=settings,
        commands=command_receipts,
        artifacts_sha256=artifact_hashes,
        status="PASS",
    )


def _copy_artifacts(tmp_path: Path) -> tuple[Path, ReleaseExportReport, ProjectConfig]:
    root = tmp_path
    board_path = root / "projects/synthetic/nettie-synthetic.kicad_pcb"
    board_path.parent.mkdir(parents=True)
    shutil.copyfile(
        Path(__file__).parent
        / "fixtures"
        / "pcb-export-connectivity"
        / "nettie-synthetic.kicad_pcb",
        board_path,
    )
    output = root / "build/release"
    fabrication = output / "fabrication"
    fabrication.mkdir(parents=True)
    for source in FIXTURE_ROOT.iterdir():
        if source.is_file() and source.suffix in {".gbr", ".drl", ".d356"}:
            shutil.copyfile(source, fabrication / source.name)
    config = cast(
        ProjectConfig,
        SimpleNamespace(
            project_id="synthetic",
            toolchain_id="kicad-10",
            kicad_version="10.0.5",
            image="registry.example/ki:10.0.5@sha256:" + "8" * 64,
            project="projects/synthetic/nettie-synthetic.kicad_pro",
        ),
    )
    return output, _report(root, output), config


def _containerize_release_commands(
    root: Path,
    report: ReleaseExportReport,
    *,
    replace_output_path: str | None = None,
) -> ReleaseExportReport:
    commands = dict(report.commands)
    for name in ("gerbers", "drill", "ipcd356"):
        command = commands[name]
        arguments: list[str] = []
        for argument in command.argv:
            try:
                relative = Path(argument).relative_to(root)
            except ValueError:
                arguments.append(argument)
            else:
                path = f"/work/{relative.as_posix()}"
                if replace_output_path is not None and "build/release/fabrication" in path:
                    path = replace_output_path
                arguments.append(path)
        commands[name] = command.model_copy(update={"argv": tuple(arguments)})
    return report.model_copy(update={"commands": commands})


def test_release_inputs_bind_every_native_copper_layer_and_drill_output(
    tmp_path: Path,
) -> None:
    output, report, config = _copy_artifacts(tmp_path)

    result = _bind_verified_report(
        tmp_path,
        output,
        report,
        REPORT_SHA,
        _authorization(),
        config,
    )

    assert result.source_commit == COMMIT
    assert result.project_configuration_identity == _identity()
    assert tuple(item.layer for item in result.copper_layers) == ("F.Cu", "B.Cu")
    assert tuple(item.geometry.file_function for item in result.copper_layers) == (
        ("Copper", "L1", "Top"),
        ("Copper", "L2", "Bot"),
    )
    assert result.plated_drill.sha256 == digest(result.plated_drill.path)
    assert result.nonplated_drill.sha256 == digest(result.nonplated_drill.path)
    assert result.ipc_d356.sha256 == digest(result.ipc_d356.path)


def test_container_export_commands_bind_checkout_relative_paths(tmp_path: Path) -> None:
    output, report, config = _copy_artifacts(tmp_path)
    report = _containerize_release_commands(tmp_path, report)

    result = _bind_verified_report(
        tmp_path,
        output,
        report,
        REPORT_SHA,
        _authorization(),
        config,
    )

    assert result.source_commit == COMMIT
    assert tuple(item.layer for item in result.copper_layers) == ("F.Cu", "B.Cu")


@pytest.mark.parametrize(
    "path",
    ("/outside/fabrication", "/work/../outside/fabrication"),
)
def test_container_export_command_paths_outside_checkout_are_rejected(
    tmp_path: Path,
    path: str,
) -> None:
    output, report, config = _copy_artifacts(tmp_path)
    report = _containerize_release_commands(tmp_path, report, replace_output_path=path)

    with pytest.raises(IncompleteGerberEvidence, match="Release gerbers command"):
        _bind_verified_report(
            tmp_path,
            output,
            report,
            REPORT_SHA,
            _authorization(),
            config,
        )


def test_release_artifact_hash_mismatch_fails_closed(tmp_path: Path) -> None:
    output, report, config = _copy_artifacts(tmp_path)
    (output / "fabrication/nettie-synthetic-B_Cu.gbr").write_text("mutated")

    with pytest.raises(IncompleteGerberEvidence, match="differs from its export report"):
        _bind_verified_report(
            tmp_path,
            output,
            report,
            REPORT_SHA,
            _authorization(),
            config,
        )


def test_export_with_missing_native_copper_layer_is_incomplete(tmp_path: Path) -> None:
    output, report, config = _copy_artifacts(tmp_path)
    report = report.model_copy(
        update={
            "artifacts_sha256": {
                key: value
                for key, value in report.artifacts_sha256.items()
                if not key.endswith("nettie-synthetic-B_Cu.gbr")
            }
        }
    )

    with pytest.raises(IncompleteGerberEvidence, match="does not inventory"):
        _bind_verified_report(
            tmp_path,
            output,
            report,
            REPORT_SHA,
            _authorization(),
            config,
        )


def test_release_export_from_different_commit_cannot_bind_native_authorization(
    tmp_path: Path,
) -> None:
    output, report, config = _copy_artifacts(tmp_path)
    report = report.model_copy(update={"source": SourceState(commit="0" * 40, clean=True)})

    with pytest.raises(IncompleteGerberEvidence, match="do not share one source identity"):
        _bind_verified_report(
            tmp_path,
            output,
            report,
            REPORT_SHA,
            _authorization(),
            config,
        )


def test_plated_and_nonplated_drill_file_functions_cannot_be_swapped(tmp_path: Path) -> None:
    output, report, config = _copy_artifacts(tmp_path)
    plated = output / "fabrication/nettie-synthetic-PTH.drl"
    nonplated = output / "fabrication/nettie-synthetic-NPTH.drl"
    plated_bytes = plated.read_bytes()
    nonplated_bytes = nonplated.read_bytes()
    plated.write_bytes(nonplated_bytes)
    nonplated.write_bytes(plated_bytes)

    with pytest.raises(IncompleteGerberEvidence, match="differs from its export report"):
        _bind_verified_report(
            tmp_path,
            output,
            report,
            REPORT_SHA,
            _authorization(),
            config,
        )


def test_public_capture_runs_current_export_and_electrical_evidence_verifiers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import kicad_tooling.hwrepo.pcb_gerber_x2_release_inputs as release_inputs

    output, report, config = _copy_artifacts(tmp_path)
    receipt = output / "exports.json"
    receipt.write_text(report.model_dump_json(), encoding="utf-8")
    source = SourceState(commit=COMMIT, clean=True)
    capture = SimpleNamespace(source=source)
    calls: list[str] = []
    monkeypatch.setattr(release_inputs, "capture_source_state", lambda root: capture)
    monkeypatch.setattr(
        release_inputs,
        "resolve_project",
        lambda root, project_id: SimpleNamespace(config="projects/synthetic/project.json"),
    )

    def verify(*args: object, **kwargs: object) -> ReleaseExportReport:
        calls.append("release")
        return report

    def authorization(root: Path, electrical_receipt: Path) -> PcbGerberX2NetTieAuthorization:
        calls.append("electrical")
        return _authorization()

    monkeypatch.setattr(release_inputs, "verify_exports", verify)
    monkeypatch.setattr(
        release_inputs, "load_current_gerber_x2_net_tie_authorization", authorization
    )
    monkeypatch.setattr(release_inputs, "selected_config", lambda root, project_id: config)

    result = capture_current_pcb_gerber_x2_release_inputs(
        tmp_path,
        receipt,
        tmp_path / "build/electrical/electrical.json",
    )

    assert calls == ["release", "electrical"]
    assert len(result.copper_layers) == 2
