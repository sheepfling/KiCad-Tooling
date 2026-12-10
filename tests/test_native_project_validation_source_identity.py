"""Native validation receipts retain immutable source and artifact identities."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.catalog_source_models import CatalogSourceIdentity
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.native_evidence import _require_native_configuration_identity
from kicad_tooling.hwrepo.native_project_validation import validate_project
from kicad_tooling.hwrepo.native_project_validation_models import (
    CheckEvidence,
    NativeProjectValidationRequest,
    ValidationSummary,
)
from kicad_tooling.hwrepo.native_summary_binding import validate_native_toolchain
from kicad_tooling.hwrepo.project_configuration_sources import (
    ProjectConfigurationSources,
    capture_project_configuration_by_id,
)
from kicad_tooling.hwrepo.source_state_models import (
    SerializedPathDigestInventory,
    SourceState,
    SourceStateCaptureComparison,
    SourceStateCaptureComparisonStatus,
    SourceStateCaptureResult,
    SourceStateCaptureStatus,
)
from tests.synthetic_design_lint_project import synthetic_design_lint_project

pytestmark = pytest.mark.evidence_lint


def _schema_two_capture() -> tuple[SourceState, SourceStateCaptureComparison]:
    source = SourceState(commit=None, clean=False)
    captured = SourceStateCaptureResult(
        status=SourceStateCaptureStatus.CAPTURED,
        source=source,
    )
    return source, SourceStateCaptureComparison.from_results(captured, captured)


def _schema_two_checks(sources: ProjectConfigurationSources) -> dict[str, CheckEvidence]:
    source_map = sources.source_hashes
    checks = {
        name: CheckEvidence(status="PASS")
        for name in (
            "source_scope",
            "toolchain",
            "source_unchanged",
            "repository_source_capture",
            "governance",
            "repository",
            "product_policy",
        )
    }
    checks["project_configuration_sources"] = CheckEvidence(
        status="PASS",
        files=tuple(source_map),
        source_hashes=source_map,
    )
    return checks


def _schema_two_summary(
    sources: ProjectConfigurationSources, checks: dict[str, CheckEvidence]
) -> ValidationSummary:
    source, comparison = _schema_two_capture()
    return ValidationSummary(
        schema_version="2",
        timestamp_utc="synthetic",
        checked_commit="LOCAL_UNBOUND",
        source=source,
        source_capture=comparison,
        project_id=sources.project.id,
        project_kind=sources.config.kind,
        toolchains_catalog_source=sources.toolchains_catalog_source,
        project_configuration_identity=sources.identity,
        checks=checks,
        status="PASS",
        artifacts_sha256={},
    )


def test_check_source_hashes_copy_freeze_and_keep_mapping_json() -> None:
    source_hashes = {"projects/demo/main.kicad_sch": "a" * 64}
    check = CheckEvidence(status="PASS", source_hashes=source_hashes)
    source_hashes.clear()
    expected = {"projects/demo/main.kicad_sch": "a" * 64}

    assert check.source_hashes == expected
    with pytest.raises(TypeError):
        check.source_hashes["projects/demo/child.kicad_sch"] = "b" * 64  # type: ignore[index]
    assert get_type_hints(CheckEvidence, include_extras=True)["source_hashes"] == (
        SerializedPathDigestInventory
    )
    assert type(check.model_dump(mode="json")["source_hashes"]) is dict
    assert check.model_dump(mode="json")["source_hashes"] == expected

    unchecked_copy = CheckEvidence(status="PASS").model_copy(
        update={"source_hashes": MappingProxyType(expected)}
    )
    assert unchecked_copy.model_dump(mode="json")["source_hashes"] == expected


def test_validation_summary_freezes_check_and_artifact_indexes() -> None:
    checks = {"source_scope": CheckEvidence(status="PASS")}
    artifacts = {"validation.json": "c" * 64}
    summary = ValidationSummary(
        timestamp_utc="synthetic",
        checked_commit="LOCAL-SYNTHETIC",
        checks=checks,
        status="PASS",
        artifacts_sha256=artifacts,
    )
    checks.clear()
    artifacts.clear()

    expected_checks = {"source_scope": CheckEvidence(status="PASS")}
    expected_artifacts = {"validation.json": "c" * 64}
    assert summary.checks == expected_checks
    assert summary.artifacts_sha256 == expected_artifacts
    with pytest.raises(TypeError):
        summary.checks["erc"] = CheckEvidence(status="FAIL")  # type: ignore[index]
    with pytest.raises(TypeError):
        summary.artifacts_sha256["other.json"] = "d" * 64  # type: ignore[index]

    serialized = summary.model_dump(mode="json")
    assert type(serialized["checks"]) is dict
    assert type(serialized["artifacts_sha256"]) is dict
    assert serialized["artifacts_sha256"] == expected_artifacts
    restored = ValidationSummary.model_validate_json(summary.model_dump_json())
    assert restored.checks == expected_checks
    assert restored.artifacts_sha256 == expected_artifacts


def test_validation_summary_roundtrips_the_typed_toolchain_catalog_identity() -> None:
    source = CatalogSourceIdentity(path="catalog/toolchains.json", sha256="d" * 64)
    summary = ValidationSummary(
        timestamp_utc="synthetic",
        checked_commit="LOCAL-SYNTHETIC",
        checks={"toolchain": CheckEvidence(status="PASS")},
        status="PASS",
        artifacts_sha256={},
        toolchains_catalog_source=source,
    )

    serialized = summary.model_dump(mode="json")
    assert serialized["toolchains_catalog_source"] == {
        "path": "catalog/toolchains.json",
        "sha256": "d" * 64,
    }
    restored = ValidationSummary.model_validate_json(summary.model_dump_json())
    assert restored.toolchains_catalog_source == source


def test_native_summary_requires_stable_source_capture_for_pass() -> None:
    before_source = SourceState(commit="a" * 40, clean=False)
    after_source = SourceState(commit="b" * 40, clean=False)
    before = SourceStateCaptureResult(
        status=SourceStateCaptureStatus.CAPTURED,
        source=before_source,
    )
    after = SourceStateCaptureResult(
        status=SourceStateCaptureStatus.CAPTURED,
        source=after_source,
    )
    comparison = SourceStateCaptureComparison.from_results(before, after)

    assert comparison.status == SourceStateCaptureComparisonStatus.CHANGED
    with pytest.raises(ValueError, match="cannot pass without stable repository source capture"):
        ValidationSummary(
            timestamp_utc="synthetic",
            checked_commit=before_source.commit or "LOCAL_UNBOUND",
            source=before_source,
            source_capture=comparison,
            checks={
                "repository_source_capture": CheckEvidence(
                    status="FAIL",
                    error="Repository source changed during native validation",
                )
            },
            status="PASS",
            artifacts_sha256={},
        )


def test_native_validation_keeps_local_unbound_distinct_from_failed_capture(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local_state = SourceState(commit=None, clean=False)
    captured_local_state = SourceStateCaptureResult(
        status=SourceStateCaptureStatus.CAPTURED,
        source=local_state,
    )
    unavailable = SourceStateCaptureResult(
        status=SourceStateCaptureStatus.UNAVAILABLE,
        error_type="OSError",
        detail="cannot read Git metadata",
    )

    def capture_config_failure(*_args: object, **_kwargs: object) -> None:
        raise ValueError("synthetic configuration unavailable")

    def hash_failure(*_args: object, **_kwargs: object) -> None:
        raise ValueError("synthetic project inventory unavailable")

    monkeypatch.setattr(
        "kicad_tooling.hwrepo.native_project_validation.capture_project_configuration_by_manifest",
        capture_config_failure,
    )
    monkeypatch.setattr(
        "kicad_tooling.hwrepo.native_project_validation.hash_project_sources",
        hash_failure,
    )
    captures = iter((captured_local_state, captured_local_state, unavailable, unavailable))
    monkeypatch.setattr(
        "kicad_tooling.hwrepo.native_project_validation.capture_source_state",
        lambda _root: next(captures),
    )
    monkeypatch.setattr(
        "kicad_tooling.hwrepo.native_project_validation.execute",
        lambda *_args, **_kwargs: pytest.fail("native command ran after failed source capture"),
    )

    local_report = validate_project(
        tmp_path,
        NativeProjectValidationRequest(
            output=tmp_path / "build/native/local-unbound",
            cli="kicad-cli",
        ),
    )
    unavailable_report = validate_project(
        tmp_path,
        NativeProjectValidationRequest(
            output=tmp_path / "build/native/unavailable",
            cli="kicad-cli",
        ),
    )

    assert local_report.checked_commit == "LOCAL_UNBOUND"
    assert local_report.source is not None and local_report.source.commit is None
    assert local_report.source_capture is not None
    assert local_report.source_capture.status == SourceStateCaptureComparisonStatus.STABLE
    assert local_report.checks["repository_source_capture"].status == "PASS"
    assert unavailable_report.checked_commit == "SOURCE_CAPTURE_UNAVAILABLE"
    assert unavailable_report.source is None
    assert unavailable_report.source_capture is not None
    assert (
        unavailable_report.source_capture.status == SourceStateCaptureComparisonStatus.UNAVAILABLE
    )
    assert unavailable_report.checks["repository_source_capture"].status == "FAIL"
    assert "cannot read Git metadata" in (
        unavailable_report.checks["repository_source_capture"].error or ""
    )


def test_native_schema_two_binds_configuration_roles_and_legacy_hash_check(
    tmp_path: Path,
) -> None:
    root, _ = synthetic_design_lint_project(tmp_path, DesignLintPolicy())
    sources = capture_project_configuration_by_id(root, "controller")
    checks = _schema_two_checks(sources)
    summary = _schema_two_summary(sources, checks)

    restored = ValidationSummary.model_validate_json(summary.model_dump_json())
    assert restored.project_configuration_identity == sources.identity
    assert restored.checks["project_configuration_sources"].source_hashes == (
        sources.identity.source_hashes
    )

    changed_hashes = dict(sources.identity.source_hashes)
    changed_hashes[sources.identity.project_manifest.path] = "f" * 64
    with pytest.raises(ValueError, match="hash check differs from project configuration identity"):
        changed_checks = dict(checks)
        changed_checks["project_configuration_sources"] = CheckEvidence(
            status="PASS",
            files=tuple(changed_hashes),
            source_hashes=changed_hashes,
        )
        _schema_two_summary(sources, changed_checks)


def test_schema_two_native_pass_requires_present_successful_checks(tmp_path: Path) -> None:
    root, _ = synthetic_design_lint_project(tmp_path, DesignLintPolicy())
    sources = capture_project_configuration_by_id(root, "controller")

    missing = _schema_two_checks(sources)
    del missing["toolchain"]
    with pytest.raises(ValueError, match="missing required checks: toolchain"):
        _schema_two_summary(sources, missing)

    failed = _schema_two_checks(sources)
    failed["erc"] = CheckEvidence(status="FAIL", error="synthetic failed check")
    with pytest.raises(ValueError, match="conflicts with check evidence: erc"):
        _schema_two_summary(sources, failed)


def test_native_schema_one_uses_legacy_configuration_hashes_without_synthetic_identity(
    tmp_path: Path,
) -> None:
    root, _ = synthetic_design_lint_project(tmp_path, DesignLintPolicy())
    sources = capture_project_configuration_by_id(root, "controller")
    legacy = ValidationSummary(
        schema_version="1",
        timestamp_utc="historical synthetic receipt",
        checked_commit="LOCAL-SYNTHETIC",
        project_id=sources.project.id,
        toolchains_catalog_source=sources.toolchains_catalog_source,
        checks={
            "project_configuration_sources": CheckEvidence(
                status="PASS",
                files=tuple(sources.source_hashes),
                source_hashes=sources.source_hashes,
            )
        },
        status="PASS",
        artifacts_sha256={},
    )

    assert legacy.project_configuration_identity is None
    _require_native_configuration_identity(legacy, sources, required=True)

    changed_hashes = dict(sources.source_hashes)
    changed_hashes[sources.identity.checks_contract.path] = "f" * 64
    changed = legacy.model_copy(
        update={
            "checks": {
                "project_configuration_sources": CheckEvidence(
                    status="PASS",
                    files=tuple(changed_hashes),
                    source_hashes=changed_hashes,
                )
            }
        }
    )
    with pytest.raises(ValueError, match="different project configuration capture"):
        _require_native_configuration_identity(changed, sources, required=True)


def test_native_toolchain_binding_requires_the_captured_catalog_identity(
    tmp_path: Path,
) -> None:
    root, summary_path = synthetic_design_lint_project(tmp_path, DesignLintPolicy())
    sources = capture_project_configuration_by_id(root, "controller")
    summary = ValidationSummary.model_validate_json(summary_path.read_text(encoding="utf-8"))

    validate_native_toolchain(
        summary,
        sources.config,
        sources.toolchains_catalog_source,
    )

    missing = summary.model_copy(update={"toolchains_catalog_source": None})
    with pytest.raises(ValueError, match="no toolchain-catalog source identity"):
        validate_native_toolchain(missing, sources.config, sources.toolchains_catalog_source)

    different_source = CatalogSourceIdentity(
        path=sources.toolchains_catalog_source.path,
        sha256="f" * 64,
    )
    changed = summary.model_copy(update={"toolchains_catalog_source": different_source})
    with pytest.raises(ValueError, match="source differs from current project"):
        validate_native_toolchain(changed, sources.config, sources.toolchains_catalog_source)
