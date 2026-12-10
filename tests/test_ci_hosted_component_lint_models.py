"""Guard the typed, source-bound component fixture route."""

from __future__ import annotations

import hashlib
from dataclasses import replace
from pathlib import Path, PurePosixPath
from types import SimpleNamespace
from typing import cast, get_type_hints

import pytest

import kicad_tooling.ci_hosted_component_lint as component_lint_service
from kicad_tooling.ci_hosted_component_lint_models import (
    ComponentLintFixtureCase,
    ComponentLintFixtureLaneResult,
)
from kicad_tooling.ci_hosted_native_fixture_models import FixtureSourceEvidence
from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.models import DesignLintPolicy
from kicad_tooling.hwrepo.native_erc_report import KiCadErcReport
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract

pytestmark = pytest.mark.architecture


class _Log:
    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.events: list[tuple[str, str, dict[str, str | float]]] = []

    def event(self, stage: str, status: str, **details: str | float) -> None:
        self.events.append((stage, status, details))


def test_lane_boundary_uses_typed_cases_and_returns_source_bound_evidence() -> None:
    hints = get_type_hints(component_lint_service.component_lint_fixture_lane)

    assert hints["cases"] == tuple[ComponentLintFixtureCase, ...]
    assert hints["return"] is ComponentLintFixtureLaneResult
    assert "fixtures" not in hints
    assert "expected_subjects" not in hints


@pytest.mark.parametrize(
    "case_id, fixture_path",
    (
        ("../unsafe", "fault.kicad_sch"),
        ("fault", "../fault.kicad_sch"),
        ("fault", "/absolute/fault.kicad_sch"),
        ("fault", "fault.sch"),
    ),
)
def test_fixture_case_rejects_unsafe_output_names_and_paths(
    case_id: str,
    fixture_path: str,
) -> None:
    with pytest.raises(ValueError):
        ComponentLintFixtureCase(case_id, PurePosixPath(fixture_path))


def test_lane_returns_fixture_provenance_with_both_native_runs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project_root = tmp_path / "project"
    log_directory = project_root / "build" / "component-fixtures"
    log_directory.mkdir(parents=True)
    tooling_root = tmp_path / "tooling"
    fixture_path = tooling_root / "tests/fixtures/design_lint/nested/control.kicad_sch"
    fixture_path.parent.mkdir(parents=True)
    fixture_path.write_text("(kicad_sch synthetic-control)", encoding="utf-8")
    observed = NetlistContract(components={}, nets={})
    erc_report = KiCadErcReport(kicad_version="10.0.5", violations=())
    command_args: list[tuple[str, ...]] = []
    mutate_fixture_after_export = False
    original_fixture_bytes = fixture_path.read_bytes()

    class FakeCommand:
        returncode = 0
        error = None
        stderr = ""

    def digest(path: Path) -> str:
        content = path.read_bytes() if path.is_file() else path.name.encode("utf-8")
        return hashlib.sha256(content).hexdigest()

    def run_command(_root: Path, argv: tuple[str, ...], *, timeout: int) -> FakeCommand:
        if mutate_fixture_after_export:
            fixture_path.write_text("(kicad_sch changed-during-export)", encoding="utf-8")
        assert timeout == 600
        command_args.append(argv)
        return FakeCommand()

    def write_command_receipt(path: Path, _command: FakeCommand) -> None:
        path.write_text("{}", encoding="utf-8")

    def fake_selected_config(_root: Path, _project: str) -> SimpleNamespace:
        return SimpleNamespace(image="kicad-image", kicad_version="10.0.5")

    monkeypatch.setattr(
        component_lint_service,
        "selected_config",
        fake_selected_config,
    )
    monkeypatch.setattr(component_lint_service, "tooling_checkout_root", lambda: tooling_root)

    def fake_pinned_image(_image: str) -> str:
        return "pinned-image"

    monkeypatch.setattr(component_lint_service, "pinned_image", fake_pinned_image)
    monkeypatch.setattr(component_lint_service, "run_command", run_command)
    monkeypatch.setattr(component_lint_service, "write_model", write_command_receipt)

    def fake_read_netlist(_path: Path) -> NetlistContract:
        return observed

    def fake_read_erc_report(_path: Path) -> KiCadErcReport:
        return erc_report

    monkeypatch.setattr(component_lint_service, "read_netlist", fake_read_netlist)
    monkeypatch.setattr(component_lint_service, "read_kicad_erc_report", fake_read_erc_report)

    def fake_evaluate(
        project_id: str,
        coach: ContractCoachReport,
        _policy: DesignLintPolicy | None,
    ) -> DesignLintReport:
        return DesignLintReport(
            project_id=project_id,
            status="PASS",
            netlist_sha256=coach.netlist_sha256,
        )

    monkeypatch.setattr(
        component_lint_service,
        "evaluate",
        fake_evaluate,
    )
    monkeypatch.setattr(component_lint_service, "digest", digest)

    log = _Log(log_directory)
    case = ComponentLintFixtureCase(
        "control",
        PurePosixPath("nested/control.kicad_sch"),
    )

    def run_lane() -> ComponentLintFixtureLaneResult:
        return component_lint_service.component_lint_fixture_lane(
            project_root,
            project="synthetic-project",
            image="kicad-image",
            log=cast(HostedLog, log),
            fixture_prefix="component-lint",
            project_id_prefix="synthetic-component",
            rule_id="component.synthetic",
            cases=(case,),
        )

    lane = run_lane()

    assert len(command_args) == 1
    assert "--network" in command_args[0]
    assert command_args[0][command_args[0].index("--network") + 1] == "none"
    assert "/fixtures/nested/control.kicad_sch" in command_args[0][-1]
    assert lane.kicad_version == "10.0.5"
    assert lane.image == "kicad-image"
    assert lane.command_receipt.is_file()
    assert lane.command_receipt_sha256 == hashlib.sha256(b"{}").hexdigest()
    fixture = lane.fixture("control")
    assert fixture.case == case
    assert fixture.source.path == fixture_path.resolve()
    assert fixture.source.sha256 == hashlib.sha256(fixture_path.read_bytes()).hexdigest()
    assert fixture.runs.first.netlist.contract == observed
    assert fixture.runs.first.netlist.netlist_sha256 != fixture.runs.repeat.netlist.netlist_sha256
    assert (
        fixture.runs.first.netlist.normalized_sha256
        == fixture.runs.repeat.netlist.normalized_sha256
    )
    assert fixture.runs.first.erc_report.report == erc_report
    assert (
        fixture.runs.first.erc_report.normalized_sha256
        == fixture.runs.repeat.erc_report.normalized_sha256
    )
    assert fixture.runs.first.lint_report.status == "PASS"
    assert fixture.runs.repeat.lint_report.status == "PASS"
    assert (
        fixture.runs.first.lint_report.netlist_sha256 == fixture.runs.first.netlist.netlist_sha256
    )
    assert (
        fixture.runs.repeat.lint_report.netlist_sha256 == fixture.runs.repeat.netlist.netlist_sha256
    )
    assert log.events[-1][0] == "component-lint/control"
    mismatched_netlist_sha = hashlib.sha256(b"different netlist").hexdigest()
    mismatched_report = fixture.runs.first.lint_report.model_copy(
        update={"netlist_sha256": mismatched_netlist_sha}
    )
    with pytest.raises(ValueError, match="does not match the retained netlist"):
        replace(fixture.runs.first, lint_report=mismatched_report)
    mismatched_source = FixtureSourceEvidence(
        path=fixture_path.parent.parent / "other" / fixture_path.name,
        sha256=fixture.source.sha256,
    )
    with pytest.raises(ValueError, match="source identity does not match"):
        replace(fixture, source=mismatched_source)
    with pytest.raises(ValueError, match="receipt differs from its recorded digest"):
        replace(lane, command_receipt_sha256="0" * 64)
    receipt_bytes = lane.command_receipt.read_bytes()
    lane.command_receipt.write_text('{"changed":true}', encoding="utf-8")
    try:
        with pytest.raises(ValueError, match="receipt differs from its recorded digest"):
            replace(lane)
    finally:
        lane.command_receipt.write_bytes(receipt_bytes)
    mutate_fixture_after_export = True
    try:
        with pytest.raises(ValueError, match="source changed during export"):
            run_lane()
    finally:
        fixture_path.write_bytes(original_fixture_bytes)
    with pytest.raises(KeyError, match="missing"):
        lane.fixture("missing")
