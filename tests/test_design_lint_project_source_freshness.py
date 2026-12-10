"""Project lint must not return stale findings after source changes mid-run."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path

import pytest

from kicad_tooling.hwrepo import (
    contract_coach,
    design_lint_evaluation_report_inputs,
    design_lint_project_inspection,
)
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_connectivity_snapshot_models import (
    DesignLintConnectivitySnapshot,
    DesignLintConnectivitySnapshotContext,
)
from kicad_tooling.hwrepo.design_lint_evaluation_types import DesignLintEvaluationRequest
from kicad_tooling.hwrepo.design_lint_project_inspection import inspect_design_lint_summary
from kicad_tooling.hwrepo.design_lint_project_sources import DesignLintProjectSources
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.discovery import ProjectConfigDocument
from kicad_tooling.hwrepo.electrical_project_context import ElectricalProjectContext
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import (
    ContractCoachReport,
    DesignLintPolicy,
    NetlistContract,
    ProjectManifest,
    ToolchainsCatalog,
)
from kicad_tooling.hwrepo.project_configuration_sources import ProjectConfigurationSources
from tests.mcp_parity_support import parity_design_lint_policy
from tests.synthetic_design_lint_project import synthetic_design_lint_project

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


def _change_after_capture(monkeypatch: pytest.MonkeyPatch, change: Callable[[], None]) -> None:
    capture = design_lint_evaluation_report_inputs.capture_connectivity_snapshot_if_available

    def capture_then_change(
        *,
        project_id: str,
        observed: NetlistContract | None,
        source_hashes: Mapping[str, str],
        netlist_sha256: str | None,
        context: DesignLintConnectivitySnapshotContext | None,
    ) -> DesignLintConnectivitySnapshot | None:
        snapshot = capture(
            project_id=project_id,
            observed=observed,
            source_hashes=source_hashes,
            netlist_sha256=netlist_sha256,
            context=context,
        )
        change()
        return snapshot

    monkeypatch.setattr(
        design_lint_evaluation_report_inputs,
        "capture_connectivity_snapshot_if_available",
        capture_then_change,
    )


def test_report_policy_identity_projects_from_one_captured_config_document(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, native = synthetic_design_lint_project(
        tmp_path, parity_design_lint_policy(DesignLintPolicy())
    )
    captured: list[DesignLintProjectSources] = []
    capture = design_lint_project_inspection.capture_design_lint_project_sources

    def capture_sources(
        project_root: Path,
        project_id: str,
        *,
        configuration_sources: ProjectConfigurationSources | None = None,
    ) -> DesignLintProjectSources:
        sources = capture(
            project_root,
            project_id,
            configuration_sources=configuration_sources,
        )
        captured.append(sources)
        return sources

    monkeypatch.setattr(
        design_lint_project_inspection,
        "capture_design_lint_project_sources",
        capture_sources,
    )

    report = inspect_design_lint_summary(root, "controller", native)

    assert report.status != "BLOCKED", report.issues
    assert len(captured) == 1
    sources = captured[0]
    assert sources.config.design_lint is sources.config_document.test_contract.value.design_lint
    assert report.project_manifest_sha256 == sources.entry.source.sha256
    assert report.policy_path == sources.config_document.test_contract.source.path
    assert report.policy_sha256 == sources.config_document.test_contract.source.sha256
    assert sources.toolchains_document.source.path == sources.registry.registry.catalogs.toolchains
    selected_toolchain = next(
        item
        for item in sources.toolchains_document.value.toolchains
        if item.id == sources.config_document.value.toolchain_id
    )
    assert sources.config_document.value.kicad_version == selected_toolchain.kicad_version
    assert sources.config_document.value.cli_profile == selected_toolchain.cli_profile
    assert sources.config_document.value.image == selected_toolchain.image


def test_contract_coach_consumes_the_inspection_config_capture(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, native = synthetic_design_lint_project(
        tmp_path, parity_design_lint_policy(DesignLintPolicy())
    )
    captured: list[DesignLintProjectSources] = []
    capture = design_lint_project_inspection.capture_design_lint_project_sources

    def capture_sources(
        project_root: Path,
        project_id: str,
        *,
        configuration_sources: ProjectConfigurationSources | None = None,
    ) -> DesignLintProjectSources:
        sources = capture(
            project_root,
            project_id,
            configuration_sources=configuration_sources,
        )
        captured.append(sources)
        return sources

    resolve = contract_coach.resolve_electrical_project_context
    consumed_documents: list[ProjectConfigDocument | None] = []

    def resolve_from_capture(
        project_root: Path,
        project_id: str,
        *,
        project_config_document: ProjectConfigDocument | None = None,
    ) -> ElectricalProjectContext:
        consumed_documents.append(project_config_document)
        return resolve(
            project_root,
            project_id,
            project_config_document=project_config_document,
        )

    monkeypatch.setattr(
        design_lint_project_inspection,
        "capture_design_lint_project_sources",
        capture_sources,
    )
    monkeypatch.setattr(
        contract_coach,
        "resolve_electrical_project_context",
        resolve_from_capture,
    )
    inspected_configurations: list[ProjectConfigurationSources | None] = []
    inspect = design_lint_project_inspection.inspect_contract_summary

    def inspect_from_capture(
        project_root: Path,
        project_id: str,
        native_summary: Path,
        *,
        project_configuration_sources: ProjectConfigurationSources | None = None,
    ) -> ContractCoachReport:
        inspected_configurations.append(project_configuration_sources)
        return inspect(
            project_root,
            project_id,
            native_summary,
            project_configuration_sources=project_configuration_sources,
        )

    monkeypatch.setattr(
        design_lint_project_inspection,
        "inspect_contract_summary",
        inspect_from_capture,
    )

    report = inspect_design_lint_summary(root, "controller", native)

    assert report.status != "BLOCKED", report.issues
    assert len(captured) == 1
    assert consumed_documents == [captured[0].config_document]
    assert inspected_configurations == [captured[0].configuration]


@pytest.mark.parametrize(
    ("error", "exception_kind"),
    (
        (OSError("coach source unavailable"), "OSError"),
        (ValueError("coach source invalid"), "ValueError"),
        (StopIteration("coach source ended unexpectedly"), "StopIteration"),
    ),
    ids=("os-error", "value-error", "stop-iteration"),
)
def test_preflight_coach_exception_returns_typed_blocked_report(
    tmp_path: Path,
    error: Exception,
    exception_kind: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, native = synthetic_design_lint_project(
        tmp_path, parity_design_lint_policy(DesignLintPolicy())
    )

    def fail_coach(
        _root: Path,
        _project_id: str,
        _native: Path,
        *,
        project_configuration_sources: ProjectConfigurationSources | None = None,
    ) -> ContractCoachReport:
        raise error

    monkeypatch.setattr(design_lint_project_inspection, "inspect_contract_summary", fail_coach)

    report = inspect_design_lint_summary(root, "controller", native)

    assert report.status == "BLOCKED"
    assert report.native_summary == str(native)
    assert report.native_status is None
    assert report.project_manifest_sha256 is None
    assert report.policy_path is None
    assert report.policy_sha256 is None
    assert report.status_basis is not None
    abort_cause = next(
        cause for cause in report.status_basis.causes if cause.code == "project_inspection_aborted"
    )
    assert abort_cause.issue_indexes == (0,)
    assert abort_cause.project_inspection_abort is not None
    assert abort_cause.project_inspection_abort.stage == "contract_coach_capture"
    assert abort_cause.project_inspection_abort.exception_kind == exception_kind
    assert report.issues == (str(error),)


def test_not_ready_coach_route_reuses_captured_rule_mode_index(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, native = synthetic_design_lint_project(
        tmp_path, parity_design_lint_policy(DesignLintPolicy())
    )

    def blocked_coach(
        _root: Path,
        project_id: str,
        _native: Path,
        *,
        project_configuration_sources: ProjectConfigurationSources | None = None,
    ) -> ContractCoachReport:
        return ContractCoachReport(
            status="BLOCKED",
            project_id=project_id,
            issues=("Synthetic native evidence is unavailable.",),
        )

    seen: list[DesignLintEvaluationRequest] = []
    evaluate = design_lint_project_inspection.evaluate_request

    def capture_evaluation(request: DesignLintEvaluationRequest) -> DesignLintReport:
        seen.append(request)
        return evaluate(request)

    monkeypatch.setattr(design_lint_project_inspection, "inspect_contract_summary", blocked_coach)
    monkeypatch.setattr(design_lint_project_inspection, "evaluate_request", capture_evaluation)

    report = inspect_design_lint_summary(root, "controller", native)

    assert report.status == "BLOCKED"
    assert len(seen) == 1
    request = seen[0]
    assert request.rule_modes is not None
    assert request.rule_modes.policy_indexes.policy is request.policy
    assert report.rule_catalog == request.rule_modes.catalog


@pytest.mark.parametrize("change", ("edit", "add", "remove", "manifest", "policy", "remove-policy"))
def test_source_change_after_evaluation_blocks_project_inspection(
    tmp_path: Path, change: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, native = synthetic_design_lint_project(
        tmp_path, parity_design_lint_policy(DesignLintPolicy())
    )
    source = root / "projects/controller/kicad/controller.kicad_sch"
    manifest_path = root / "projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    policy_path = manifest_path.parent / manifest.checks
    manifest_sha256 = digest(manifest_path)
    policy_sha256 = digest(policy_path)

    def change_source() -> None:
        if change == "edit":
            source.write_text("changed while evaluating\n", encoding="utf-8")
        elif change == "add":
            (source.parent / "added.kicad_sch").write_text("new source\n", encoding="utf-8")
        elif change == "remove":
            source.unlink()
        elif change == "remove-policy":
            policy_path.unlink()
        else:
            path = (
                root
                / "projects/controller"
                / ("project.json" if change == "manifest" else "tests/contract.json")
            )
            path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")

    _change_after_capture(monkeypatch, change_source)
    report = inspect_design_lint_summary(root, "controller", native)
    assert report.status == "BLOCKED"
    if change == "remove-policy":
        expected = str(policy_path)
    elif change in {"manifest", "policy"}:
        expected = "Project manifest or lint policy changed during inspection"
    else:
        expected = "Declared project source changed during design-lint inspection"
    assert any(expected in issue for issue in report.issues)
    assert report.status_basis is not None
    abort_cause = next(
        cause for cause in report.status_basis.causes if cause.code == "project_inspection_aborted"
    )
    assert abort_cause.project_inspection_abort is not None
    assert abort_cause.project_inspection_abort.stage == "source_freshness_validation"
    assert abort_cause.project_inspection_abort.exception_kind == (
        "OSError" if change == "remove-policy" else "ValueError"
    )
    assert report.connectivity_snapshot is None
    assert report.project_manifest_sha256 == manifest_sha256
    assert report.policy_path == policy_path.relative_to(root).as_posix()
    assert report.policy_sha256 == policy_sha256


@pytest.mark.parametrize("filename", ("summary.json", "netlist.xml", "netlist.command.json"))
@pytest.mark.parametrize("remove", (False, True), ids=("changed", "removed"))
def test_native_evidence_change_during_lint_blocks_report(
    tmp_path: Path, filename: str, remove: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, native = synthetic_design_lint_project(
        tmp_path, parity_design_lint_policy(DesignLintPolicy())
    )
    artifact = native.parent / filename

    def change_artifact() -> None:
        if remove:
            artifact.unlink()
        else:
            artifact.write_bytes(artifact.read_bytes() + b" ")

    _change_after_capture(monkeypatch, change_artifact)
    report = inspect_design_lint_summary(root, "controller", native)
    assert report.status == "BLOCKED"
    assert "Native netlist evidence changed during design-lint inspection" in report.issues
    assert report.connectivity_snapshot is None


@pytest.mark.parametrize("filename", ("summary.json", "netlist.xml", "netlist.command.json"))
def test_native_evidence_change_while_coach_reads_is_blocked(
    tmp_path: Path, filename: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, native = synthetic_design_lint_project(
        tmp_path, parity_design_lint_policy(DesignLintPolicy())
    )
    read = contract_coach.read_netlist

    def read_then_change(path: Path) -> NetlistContract:
        observed = read(path)
        artifact = native.parent / filename
        artifact.write_bytes(artifact.read_bytes() + b" ")
        return observed

    monkeypatch.setattr(contract_coach, "read_netlist", read_then_change)
    report = contract_coach.inspect_summary(root, "controller", native)
    assert report.status == "BLOCKED"
    assert any("Native netlist evidence changed while reading" in issue for issue in report.issues)


@pytest.mark.parametrize("stage", ("after_coach", "after_snapshot"))
@pytest.mark.parametrize("field", ("version", "image"))
def test_toolchain_change_during_inspection_is_blocked(
    tmp_path: Path, stage: str, field: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, native = synthetic_design_lint_project(
        tmp_path, parity_design_lint_policy(DesignLintPolicy())
    )
    path = root / "catalog/toolchains.json"

    def change_toolchain() -> None:
        catalog = read_model(path, ToolchainsCatalog)
        record = catalog.toolchains[0]
        update = (
            {"kicad_version": "10.0.0"}
            if field == "version"
            else {"image": "registry.invalid/kicad@sha256:" + "b" * 64}
        )
        write_model(
            path, catalog.model_copy(update={"toolchains": (record.model_copy(update=update),)})
        )

    if stage == "after_coach":
        inspect = design_lint_project_inspection.inspect_contract_summary

        def inspect_then_change(
            root: Path,
            project_id: str,
            native_summary: Path,
            *,
            project_configuration_sources: ProjectConfigurationSources | None = None,
        ) -> ContractCoachReport:
            report = inspect(
                root,
                project_id,
                native_summary,
                project_configuration_sources=project_configuration_sources,
            )
            change_toolchain()
            return report

        monkeypatch.setattr(
            design_lint_project_inspection, "inspect_contract_summary", inspect_then_change
        )
    else:
        _change_after_capture(monkeypatch, change_toolchain)
    report = inspect_design_lint_summary(root, "controller", native)
    assert report.status == "BLOCKED"
    assert any("toolchain" in issue.lower() for issue in report.issues)
    assert report.connectivity_snapshot is None


def test_unchanged_source_keeps_project_inspection_available(tmp_path: Path) -> None:
    root, native = synthetic_design_lint_project(
        tmp_path, parity_design_lint_policy(DesignLintPolicy())
    )
    report = inspect_design_lint_summary(root, "controller", native)
    assert report.status != "BLOCKED", report.issues
    assert report.connectivity_snapshot is not None
    manifest_path = root / "projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    policy_path = manifest_path.parent / manifest.checks
    assert report.project_manifest_sha256 == digest(manifest_path)
    assert report.policy_path == policy_path.relative_to(root).as_posix()
    assert report.policy_sha256 == digest(policy_path)
    manifest_path = root / "projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    policy_path = manifest_path.parent / manifest.checks
    assert report.project_manifest_sha256 == digest(manifest_path)
    assert report.policy_path == policy_path.relative_to(root).as_posix()
    assert report.policy_sha256 == digest(policy_path)
