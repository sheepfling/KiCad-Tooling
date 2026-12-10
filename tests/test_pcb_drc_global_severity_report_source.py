"""Source-bound capture and saved-report replay for global PCB DRC settings."""

from __future__ import annotations

from dataclasses import fields as dataclass_fields
from inspect import getsource
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from kicad_tooling.hwrepo import pcb_drc_global_severity_candidates
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.design_lint_component_coverage import ComponentMapCoverageInputs
from kicad_tooling.hwrepo.design_lint_evaluation_types import (
    DesignLintEvaluationReportInput,
    DesignLintEvaluationRequest,
)
from kicad_tooling.hwrepo.design_lint_finding_identity import candidate_fingerprint
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_pcb_drc_candidate_binding import (
    PcbDrcCandidateSourceIdentity,
)
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_project_inspection import inspect_design_lint_request
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_report_pcb_drc_global_severity_validation import (
    validate_pcb_drc_global_severity_report_sources,
)
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import NetlistContract
from kicad_tooling.hwrepo.pcb_drc_global_severity_candidates import (
    pcb_drc_global_severity_candidates_from_report_source,
)
from kicad_tooling.hwrepo.pcb_drc_global_severity_capture import (
    capture_pcb_drc_global_severity_source_scan,
)
from kicad_tooling.hwrepo.pcb_drc_global_severity_report_source_models import (
    PcbDrcGlobalSeverityReportSourceScan,
)
from kicad_tooling.hwrepo.project_models import ProjectConfig, ProjectKind
from tests.design_lint_fixtures import coach

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.architecture,
]

PROJECT_PATH = "projects/controller.kicad_pro"


def _project(
    tmp_path: Path,
    text: str,
    *,
    kicad_version: str = "10.0.5",
    kind: ProjectKind = ProjectKind.PCB,
) -> tuple[Path, ProjectConfig, dict[str, str]]:
    root = tmp_path / "repository"
    project = root / PROJECT_PATH
    project.parent.mkdir(parents=True)
    project.write_text(text, encoding="utf-8")
    config = cast(
        ProjectConfig,
        SimpleNamespace(
            kind=kind,
            project=PROJECT_PATH,
            kicad_version=kicad_version,
        ),
    )
    return root, config, {PROJECT_PATH: digest(project)}


def _finding(candidate) -> DesignLintFinding:
    return DesignLintFinding(
        rule_id=candidate.rule_id,
        fingerprint=candidate_fingerprint(candidate),
        subject=candidate.subject,
        message=candidate.message,
        evidence=candidate.evidence,
        mode="review",
        disposition="OPEN",
    )


def test_supported_capture_retains_each_category_and_replays_all_review_families(
    tmp_path: Path,
) -> None:
    text = (
        '{"board":{"design_settings":{"rule_severities":{'
        '"unconnected_items":"ignore",'
        '"annular_width":"warning",'
        '"missing_footprint":"ignore",'
        '"length_out_of_range":"warning",'
        '"creepage":"ignore",'
        '"zones_intersect":"warning"}}}}'
    )
    root, config, source_hashes = _project(tmp_path, text)

    scan = capture_pcb_drc_global_severity_source_scan(root, config, source_hashes)
    candidates = pcb_drc_global_severity_candidates_from_report_source(scan)

    assert scan.state == "SOURCE_BOUND"
    assert scan.observed_sha256 == scan.source_sha256 == source_hashes[PROJECT_PATH]
    assert scan.core_severities is not None
    assert scan.dfm_severities is not None
    assert scan.warning_default_severities is not None
    assert scan.signal_integrity_severities is not None
    assert scan.electrical_severities is not None
    assert scan.miscellaneous_severities is not None
    assert {item.rule_id for item in candidates} == {
        "pcb.core_drc_check_ignored",
        "pcb.dfm_drc_check_warning",
        "pcb.warning_default_drc_check_ignored",
        "pcb.signal_integrity_drc_check_downgraded",
        "pcb.electrical_drc_check_downgraded",
        "pcb.miscellaneous_drc_check_downgraded",
    }


def test_bound_empty_settings_remain_distinct_from_absent_settings(tmp_path: Path) -> None:
    root, config, source_hashes = _project(tmp_path, '{"board":{"design_settings":{}}}')
    bound = capture_pcb_drc_global_severity_source_scan(root, config, source_hashes)

    project = root / PROJECT_PATH
    project.unlink()
    absent = capture_pcb_drc_global_severity_source_scan(root, config, {})

    assert bound.state == "SOURCE_BOUND"
    assert bound.core_severities == ()
    assert bound.dfm_severities == ()
    assert bound.warning_default_severities == ()
    assert bound.signal_integrity_severities == ()
    assert bound.electrical_severities == ()
    assert bound.miscellaneous_severities == ()
    assert absent.state == "ABSENT"
    assert absent.source_sha256 is None


@pytest.mark.parametrize(
    ("kicad_version", "kind", "expected_state"),
    [
        ("10.0.5", ProjectKind.SCHEMATIC, "OUT_OF_SCOPE_PROJECT_KIND"),
        ("11.0.0", ProjectKind.PCB, "UNSUPPORTED_KICAD_VERSION"),
    ],
)
def test_non_scan_project_contexts_are_retained(
    tmp_path: Path,
    kicad_version: str,
    kind: ProjectKind,
    expected_state: str,
) -> None:
    root, config, source_hashes = _project(
        tmp_path,
        "{}",
        kicad_version=kicad_version,
        kind=kind,
    )

    scan = capture_pcb_drc_global_severity_source_scan(root, config, source_hashes)

    assert scan.state == expected_state
    assert pcb_drc_global_severity_candidates_from_report_source(scan) == ()
    coach_report = coach(
        NetlistContract(components={}, nets={}),
        project_id="synthetic-non-scan-global-drc",
    ).model_copy(update={"project_kind": kind, "source_hashes": source_hashes})
    request = DesignLintEvaluationRequest(
        project_id="synthetic-non-scan-global-drc",
        coach=coach_report,
        policy=DesignLintPolicy(),
        component_map_coverage=ComponentMapCoverageInputs(),
        pcb_drc_global_severity_source_scan=scan,
    )
    assert request.pcb_drc_global_severity_source_scan == scan
    validate_pcb_drc_global_severity_report_sources(
        findings=(),
        source_scan=scan,
        source_hashes=source_hashes,
        report_status="PASS",
        schema_version="63",
        findings_complete=True,
    )


def test_capture_failures_are_typed_and_not_projected_as_clean_settings(
    tmp_path: Path,
) -> None:
    root, config, source_hashes = _project(tmp_path, '{"board":{}}')
    missing_inventory = capture_pcb_drc_global_severity_source_scan(root, config, {})

    project = root / PROJECT_PATH
    project.write_text("{", encoding="utf-8")
    malformed = capture_pcb_drc_global_severity_source_scan(
        root,
        config,
        {PROJECT_PATH: digest(project)},
    )
    changed = capture_pcb_drc_global_severity_source_scan(root, config, source_hashes)

    assert missing_inventory.state == "MISSING_FROM_SOURCE_INVENTORY"
    assert malformed.state == "MALFORMED"
    assert changed.state == "SOURCE_CHANGED"
    for scan in (missing_inventory, malformed, changed):
        with pytest.raises(ValueError):
            pcb_drc_global_severity_candidates_from_report_source(scan)


def test_schema63_replays_exact_candidates_and_binds_source_hashes(tmp_path: Path) -> None:
    root, config, source_hashes = _project(
        tmp_path,
        '{"board":{"design_settings":{"rule_severities":{"unconnected_items":"ignore"}}}}',
    )
    scan = capture_pcb_drc_global_severity_source_scan(root, config, source_hashes)
    (candidate,) = pcb_drc_global_severity_candidates_from_report_source(scan)
    project_id = "synthetic-global-drc-report-replay"
    coach_report = coach(
        NetlistContract(components={}, nets={}),
        project_id=project_id,
    ).model_copy(
        update={
            "project_kind": ProjectKind.PCB,
            "source_hashes": source_hashes,
        }
    )
    source_identity = PcbDrcCandidateSourceIdentity(
        project_id=project_id,
        project_kind=ProjectKind.PCB,
        kicad_version=config.kicad_version,
        source_hashes=source_hashes,
    )
    report = evaluate(
        project_id,
        coach_report,
        policy=DesignLintPolicy(),
        pcb_native_drc_candidates=(candidate,),
        current_pcb_drc_source_identity=source_identity,
        pcb_drc_global_severity_source_scan=scan,
    )

    assert report.schema_version == "63"
    assert report.pcb_drc_global_severity_source_scan == scan
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report
    arguments = {
        "source_scan": scan,
        "source_hashes": source_hashes,
        "report_status": "REVIEW",
        "schema_version": "63",
        "findings_complete": True,
    }

    validate_pcb_drc_global_severity_report_sources(
        findings=(_finding(candidate),),
        **arguments,
    )
    with pytest.raises(ValueError, match="match the retained settings source scan"):
        validate_pcb_drc_global_severity_report_sources(
            findings=(_finding(candidate).model_copy(update={"subject": "tampered-subject"}),),
            **arguments,
        )
    with pytest.raises(ValueError, match="match report source hashes"):
        validate_pcb_drc_global_severity_report_sources(
            findings=(_finding(candidate),),
            **{**arguments, "source_hashes": {}},
        )


def test_schema63_requires_a_scan_for_complete_reports_but_keeps_v62_compatible() -> None:
    validate_pcb_drc_global_severity_report_sources(
        findings=(),
        source_scan=None,
        source_hashes={},
        report_status="PASS",
        schema_version="62",
        findings_complete=True,
    )
    with pytest.raises(ValueError, match="requires a global PCB DRC settings source scan"):
        validate_pcb_drc_global_severity_report_sources(
            findings=(),
            source_scan=None,
            source_hashes={},
            report_status="PASS",
            schema_version="63",
            findings_complete=True,
        )


def test_new_report_field_is_typed_and_legacy_reports_cannot_claim_its_schema() -> None:
    assert "pcb_drc_global_severity_source_scan" in DesignLintReport.model_fields
    assert PcbDrcGlobalSeverityReportSourceScan.model_fields["core_severities"].annotation
    with pytest.raises(ValueError, match="require report schema version 63"):
        validate_pcb_drc_global_severity_report_sources(
            findings=(),
            source_scan=PcbDrcGlobalSeverityReportSourceScan(
                state="OUT_OF_SCOPE_PROJECT_KIND",
                project_path=PROJECT_PATH,
                project_kind=ProjectKind.SCHEMATIC,
                kicad_version="10.0.5",
            ),
            source_hashes={},
            report_status="PASS",
            schema_version="62",
            findings_complete=True,
        )


@pytest.mark.parametrize(
    "project_kind",
    (
        None,
        ProjectKind.SCHEMATIC,
        ProjectKind.SYSTEM_WIRING,
        ProjectKind.HARNESS_INTERFACE,
    ),
)
def test_evaluation_without_drc_scan_uses_pre_scan_report_schema(
    project_kind: ProjectKind | None,
) -> None:
    project_id = "synthetic-non-pcb-global-drc-schema"
    coach_report = coach(NetlistContract(components={}, nets={}), project_id=project_id).model_copy(
        update={"project_kind": project_kind}
    )
    request = DesignLintEvaluationRequest(
        project_id=project_id,
        coach=coach_report,
        policy=DesignLintPolicy(),
        component_map_coverage=ComponentMapCoverageInputs(),
    )

    assert request.report_schema_version == "60"


def test_active_rule_owners_and_report_route_are_explicit_and_review_sized() -> None:
    expected_owners = {
        "pcb.core_drc_check_ignored": "ignored_core_native_drc_check_candidates_from_settings",
        "pcb.core_drc_check_warning": "warning_core_native_drc_check_candidates_from_settings",
        "pcb.dfm_drc_check_ignored": "ignored_dfm_native_drc_check_candidates_from_settings",
        "pcb.dfm_drc_check_warning": "warning_dfm_native_drc_check_candidates_from_settings",
        "pcb.warning_default_drc_check_ignored": (
            "ignored_warning_default_native_drc_check_candidates_from_settings"
        ),
        "pcb.signal_integrity_drc_check_downgraded": (
            "downgraded_signal_integrity_drc_check_candidates_from_settings"
        ),
        "pcb.electrical_drc_check_downgraded": (
            "downgraded_electrical_drc_check_candidates_from_settings"
        ),
        "pcb.miscellaneous_drc_check_downgraded": (
            "downgraded_miscellaneous_drc_check_candidates_from_settings"
        ),
    }
    rules = {
        rule.rule_id: rule
        for rule in rule_catalog(theme="pcb", status="active").rules
        if rule.rule_id in expected_owners
    }

    assert set(rules) == set(expected_owners)
    for rule_id, function_name in expected_owners.items():
        owner = f"kicad_tooling/hwrepo/pcb_drc_global_severity_candidates.py#{function_name}"
        assert rules[rule_id].implementation_owner == owner
        assert owner in rules[rule_id].implementation_refs
        assert callable(getattr(pcb_drc_global_severity_candidates, function_name))

    request_fields = {item.name for item in dataclass_fields(DesignLintEvaluationRequest)}
    report_input_fields = {item.name for item in dataclass_fields(DesignLintEvaluationReportInput)}
    assert "pcb_drc_global_severity_source_scan" in request_fields
    assert "pcb_drc_global_severity_source_scan" in report_input_fields
    inspection_source = getsource(inspect_design_lint_request)
    assert "capture_pcb_drc_global_severity_source_scan" in inspection_source
    assert "pcb_drc_global_severity_source_scan=pcb_drc_global_severity_source_scan" in (
        inspection_source
    )

    for module in (
        "kicad_tooling/hwrepo/pcb_drc_global_severity_capture.py",
        "kicad_tooling/hwrepo/pcb_drc_global_severity_candidates.py",
        "kicad_tooling/hwrepo/pcb_drc_global_severity_report_source_models.py",
        "kicad_tooling/hwrepo/design_lint_report_pcb_drc_global_severity_validation.py",
        "tests/test_pcb_drc_global_severity_report_source.py",
    ):
        assert len(Path(module).read_text(encoding="utf-8").splitlines()) < 500
