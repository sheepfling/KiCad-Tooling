"""Source and native-preview freshness for foreign PCB conversion."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo import foreign_pcb
from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence
from kicad_tooling.hwrepo.doctor_models import EnvironmentCheck, TemplateDoctorReport
from kicad_tooling.hwrepo.foreign_pcb_models import ForeignPcbReport
from kicad_tooling.hwrepo.project_models import ProjectImportReport, ToolchainRecord
from tests.support import reference_root


def conversion_fixture(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    runner: Literal["local", "container"] = "local",
) -> tuple[Path, Path, bytes, list[Path]]:
    root = tmp_path / "repository"
    shutil.copytree(
        reference_root(),
        root,
        ignore=shutil.ignore_patterns(".git", "build", "__pycache__"),
    )
    source = tmp_path / "vendor-board.brd"
    source_bytes = b"Synthetic foreign PCB input\n"
    source.write_bytes(source_bytes)
    snapshots: list[Path] = []

    ready = TemplateDoctorReport(
        native_requested=True,
        status="PASS",
        checks=(
            EnvironmentCheck(
                id="native-runner",
                required=True,
                status="PASS",
                expected="exact KiCad",
                observed=runner,
                next_action="ready",
            ),
        ),
    )

    def run_command(_root: Path, argv: tuple[str, ...], timeout: int) -> CommandEvidence:
        assert timeout == 600
        if argv[-1] == "version":
            return CommandEvidence(
                argv=argv,
                started_utc="2026-11-17T00:00:00Z",
                returncode=0,
                stdout="10.0.5\n",
            )
        output_root = next(
            (
                Path(argument.split(":/output:rw", maxsplit=1)[0])
                for argument in argv
                if ":/output:rw" in argument
            ),
            None,
        )

        def host_path(argument: str) -> Path:
            if argument.startswith("/output/") and output_root is not None:
                return output_root / argument.removeprefix("/output/")
            return Path(argument)

        input_snapshot = host_path(argv[-1])
        snapshots.append(input_snapshot)
        assert input_snapshot != source
        assert input_snapshot.parent.name == "stage"
        assert input_snapshot.read_bytes() == source_bytes
        board = host_path(argv[argv.index("--output") + 1])
        board.write_bytes(b"(kicad_pcb (version 20260206))\n")
        report = host_path(argv[argv.index("--report-file") + 1])
        report.write_text(
            json.dumps(
                {
                    "source_format": "eagle",
                    "layer_mapping": {"top": "F.Cu"},
                    "errors": [],
                    "warnings": [],
                }
            ),
            encoding="utf-8",
        )
        if runner == "container":
            assert output_root is not None
            assert str(source.parent) not in argv
            assert argv[-1] == "/output/stage/foreign-source.brd"
        return CommandEvidence(
            argv=argv,
            started_utc="2026-11-17T00:00:00Z",
            returncode=0,
        )

    monkeypatch.setattr(foreign_pcb, "doctor", lambda *_args, **_kwargs: ready)
    monkeypatch.setattr(foreign_pcb, "cli_executable", lambda _cli: "/fake/kicad-cli")
    if runner == "container":
        monkeypatch.setattr(foreign_pcb, "docker_prefix", lambda: ("docker", "run"))
        monkeypatch.setattr(foreign_pcb, "pinned_image", lambda _image: "kicad-test-image")
    monkeypatch.setattr(foreign_pcb, "run_command", run_command)
    return root, source, source_bytes, snapshots


def convert(
    root: Path,
    source: Path,
    runner: Literal["local", "container"] = "local",
) -> ForeignPcbReport:
    return foreign_pcb.convert_pcb(
        root,
        source,
        "foreign-board",
        "kicad-10.0.5",
        runner=runner,
    )


def test_conversion_uses_and_removes_captured_source_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, source, source_bytes, snapshots = conversion_fixture(tmp_path, monkeypatch)

    report = convert(root, source)

    assert report.status == "PASS", report.error
    assert source.read_bytes() == source_bytes
    assert len(snapshots) == 1
    assert not snapshots[0].exists()
    assert report.import_preview is not None
    assert report.import_preview.copied_sha256["foreign-board.kicad_pcb"] == report.board_sha256


def test_container_conversion_mounts_the_captured_snapshot_not_the_source_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, source, source_bytes, snapshots = conversion_fixture(
        tmp_path,
        monkeypatch,
        runner="container",
    )

    report = convert(root, source, runner="container")

    assert report.status == "PASS", report.error
    assert report.runner == "container"
    assert source.read_bytes() == source_bytes
    assert len(snapshots) == 1
    assert not snapshots[0].exists()


def test_partial_snapshot_write_is_removed_from_the_diagnostic_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, source, _source_bytes, snapshots = conversion_fixture(tmp_path, monkeypatch)
    write_bytes = Path.write_bytes

    def write_partial_snapshot(path: Path, content: bytes) -> int:
        if path.name == "foreign-source.brd":
            write_bytes(path, content[:3])
            raise OSError("synthetic interrupted snapshot write")
        return write_bytes(path, content)

    monkeypatch.setattr(Path, "write_bytes", write_partial_snapshot)

    report = convert(root, source)

    stage = Path(report.run_directory) / "stage"
    assert report.status == "FAIL"
    assert "synthetic interrupted snapshot write" in (report.error or "")
    assert "convert" not in report.commands
    assert list(stage.glob("foreign-source*")) == []
    assert snapshots == []


def test_source_change_after_import_preview_fails_closeout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, source, _source_bytes, _snapshots = conversion_fixture(tmp_path, monkeypatch)
    import_project = foreign_pcb.import_project

    def mutate_after_preview(
        import_root: Path,
        source_project: Path,
        project_id: str,
        toolchain_id: str,
        dry_run: bool = False,
        expected_preview: ProjectImportReport | None = None,
    ) -> ProjectImportReport:
        preview = import_project(
            import_root,
            source_project,
            project_id,
            toolchain_id,
            dry_run,
            expected_preview,
        )
        source.write_bytes(b"changed after preview\n")
        return preview

    monkeypatch.setattr(foreign_pcb, "import_project", mutate_after_preview)

    report = convert(root, source)

    assert report.status == "FAIL"
    assert "Foreign source changed after capture" in (report.error or "")
    assert report.import_preview is not None and report.import_preview.status == "PASS"
    assert report.next_command is None


def test_toolchain_change_during_preview_fails_closeout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, source, _source_bytes, _snapshots = conversion_fixture(tmp_path, monkeypatch)
    selected_toolchain = foreign_pcb.toolchain
    calls = 0

    def change_on_recheck(repository: Path, identifier: str) -> ToolchainRecord:
        nonlocal calls
        calls += 1
        record = selected_toolchain(repository, identifier)
        if calls > 1:
            return record.model_copy(update={"kicad_version": "10.0.6"})
        return record

    monkeypatch.setattr(foreign_pcb, "toolchain", change_on_recheck)

    report = convert(root, source)

    assert report.status == "FAIL"
    assert "Selected toolchain changed during conversion" in (report.error or "")
    assert report.import_preview is not None and report.import_preview.status == "PASS"
    assert report.next_command is None


def test_preview_must_contain_exact_converted_board_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, source, _source_bytes, _snapshots = conversion_fixture(tmp_path, monkeypatch)
    import_project = foreign_pcb.import_project

    def substitute_preview(
        import_root: Path,
        source_project: Path,
        project_id: str,
        toolchain_id: str,
        dry_run: bool = False,
        expected_preview: ProjectImportReport | None = None,
    ) -> ProjectImportReport:
        preview = import_project(
            import_root,
            source_project,
            project_id,
            toolchain_id,
            dry_run,
            expected_preview,
        )
        changed_hashes = dict(preview.copied_sha256)
        changed_hashes["foreign-board.kicad_pcb"] = "0" * 64
        return preview.model_copy(update={"copied_sha256": changed_hashes})

    monkeypatch.setattr(foreign_pcb, "import_project", substitute_preview)

    report = convert(root, source)

    assert report.status == "FAIL"
    assert "does not contain the captured converted board bytes" in (report.error or "")
    assert report.import_preview is not None and report.import_preview.status == "PASS"
    assert report.next_command is None
