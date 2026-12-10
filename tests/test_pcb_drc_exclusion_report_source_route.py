"""Retain and replay per-violation PCB DRC exclusions in design-lint reports."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_component_coverage import ComponentMapCoverageInputs
from kicad_tooling.hwrepo.design_lint_evaluation_types import DesignLintEvaluationRequest
from kicad_tooling.hwrepo.design_lint_finding_identity import candidate_fingerprint
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_pcb_drc_candidate_binding import (
    PcbDrcCandidateSourceIdentity,
)
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_pcb_drc_exclusion_validation import (
    validate_pcb_drc_exclusion_report_sources,
)
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import NetlistContract
from kicad_tooling.hwrepo.pcb_drc_exclusion_report_source_capture import (
    capture_pcb_drc_exclusion_report_source_scan,
)
from kicad_tooling.hwrepo.pcb_drc_exclusion_report_source_service import (
    capture_pcb_drc_exclusion_report_source_review,
)
from kicad_tooling.hwrepo.pcb_drc_exclusion_review import (
    pcb_drc_exclusion_candidates_from_report_source,
)
from kicad_tooling.hwrepo.pcb_drc_global_severity_capture import (
    capture_pcb_drc_global_severity_source_scan,
)
from kicad_tooling.hwrepo.pcb_dru_rule_report_source_capture import (
    capture_pcb_dru_rule_report_source_scan,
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
FAULT_SETTINGS = (
    '{"board":{"design_settings":{"meta":{"version":2},"drc_exclusions":['
    '["clearance|300000|400000|33333333-3333-3333-3333-333333333333|'
    '44444444-4444-4444-4444-444444444444","Reviewed exception"],'
    '["unconnected_items|100000|200000|11111111-1111-1111-1111-111111111111|'
    '22222222-2222-2222-2222-222222222222",""]]}}}'
)


def _project(
    tmp_path: Path,
    text: str = FAULT_SETTINGS,
    *,
    kind: ProjectKind = ProjectKind.PCB,
) -> tuple[Path, ProjectConfig, dict[str, str]]:
    root = tmp_path / "repository"
    project = root / PROJECT_PATH
    project.parent.mkdir(parents=True)
    project.write_text(text, encoding="utf-8")
    config = cast(
        ProjectConfig,
        SimpleNamespace(kind=kind, project=PROJECT_PATH, kicad_version="10.0.5"),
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


def test_capture_distinguishes_absent_empty_and_populated_exclusion_lists(
    tmp_path: Path,
) -> None:
    root, config, hashes = _project(tmp_path, '{"board":{"design_settings":{}}}')
    absent_list = capture_pcb_drc_exclusion_report_source_scan(root, config, hashes)
    empty_path = root / PROJECT_PATH
    empty_path.write_text(
        '{"board":{"design_settings":{"meta":{"version":2},"drc_exclusions":[]}}}',
        encoding="utf-8",
    )
    hashes[PROJECT_PATH] = digest(empty_path)
    authored_empty = capture_pcb_drc_exclusion_report_source_scan(root, config, hashes)
    populated_root, populated_config, populated_hashes = _project(
        tmp_path / "populated",
    )
    populated = capture_pcb_drc_exclusion_report_source_scan(
        populated_root,
        populated_config,
        populated_hashes,
    )

    assert absent_list.state == "SOURCE_BOUND"
    assert absent_list.exclusion_list_present is False
    assert authored_empty.exclusion_list_present is True
    assert authored_empty.exclusions == ()
    assert populated.exclusion_list_present is True
    assert len(populated.exclusions) == 2


def test_request_selects_schema66_and_round_trips_exact_candidate_projection(
    tmp_path: Path,
) -> None:
    root, config, source_hashes = _project(tmp_path)
    review = capture_pcb_drc_exclusion_report_source_review(root, config, source_hashes)
    scan = review.source_scan
    candidates = review.candidates
    global_scan = capture_pcb_drc_global_severity_source_scan(root, config, source_hashes)
    custom_scan = capture_pcb_dru_rule_report_source_scan(root, config, source_hashes)
    project_id = "synthetic-drc-exclusion-report"
    coach_report = coach(
        NetlistContract(components={}, nets={}),
        project_id=project_id,
    ).model_copy(update={"project_kind": ProjectKind.PCB, "source_hashes": source_hashes})
    source_identity = PcbDrcCandidateSourceIdentity(
        project_id=project_id,
        project_kind=ProjectKind.PCB,
        kicad_version=config.kicad_version,
        source_hashes=source_hashes,
    )
    request = DesignLintEvaluationRequest(
        project_id=project_id,
        coach=coach_report,
        policy=DesignLintPolicy(),
        component_map_coverage=ComponentMapCoverageInputs(),
        pcb_native_drc_candidates=candidates,
        current_pcb_drc_source_identity=source_identity,
        pcb_drc_global_severity_source_scan=global_scan,
        pcb_dru_rule_report_source_scan=custom_scan,
        pcb_drc_exclusion_report_source_scan=scan,
    )
    report = evaluate(
        project_id,
        coach_report,
        policy=DesignLintPolicy(),
        pcb_native_drc_candidates=candidates,
        current_pcb_drc_source_identity=source_identity,
        pcb_drc_global_severity_source_scan=global_scan,
        pcb_dru_rule_report_source_scan=custom_scan,
        pcb_drc_exclusion_report_source_scan=scan,
    )
    restored = type(report).model_validate_json(report.model_dump_json(), strict=True)

    assert request.report_schema_version == "66"
    assert report.schema_version == "66"
    assert report.pcb_drc_exclusion_report_source_scan == scan
    assert report.pcb_thermal_pad_scope_source_scan is not None
    assert report.pcb_thermal_pad_scope_source_scan.project_kind == ProjectKind.PCB
    assert report.pcb_thermal_pad_scope_source_scan.thermal_via_map_sha256 is None
    assert restored == report
    assert tuple(item.subject for item in candidates) == tuple(
        item.subject for item in pcb_drc_exclusion_candidates_from_report_source(scan)
    )


def test_schema65_replay_rejects_omitted_findings_and_wrong_source_hash(
    tmp_path: Path,
) -> None:
    root, config, source_hashes = _project(tmp_path)
    scan = capture_pcb_drc_exclusion_report_source_scan(root, config, source_hashes)
    candidates = pcb_drc_exclusion_candidates_from_report_source(scan)
    findings = tuple(_finding(candidate) for candidate in candidates)
    arguments = {
        "source_scan": scan,
        "source_hashes": source_hashes,
        "report_status": "REVIEW",
        "schema_version": "65",
        "findings_complete": True,
    }

    validate_pcb_drc_exclusion_report_sources(findings=findings, **arguments)
    with pytest.raises(ValueError, match="must match the retained project-settings scan"):
        validate_pcb_drc_exclusion_report_sources(findings=(), **arguments)
    with pytest.raises(ValueError, match="digest must match report source hashes"):
        validate_pcb_drc_exclusion_report_sources(
            findings=findings,
            **{**arguments, "source_hashes": {PROJECT_PATH: "0" * 64}},
        )


def test_schema65_replays_an_authored_empty_exclusion_projection(tmp_path: Path) -> None:
    root, config, source_hashes = _project(
        tmp_path,
        '{"board":{"design_settings":{"meta":{"version":2},"drc_exclusions":[]}}}',
    )
    exclusion_scan = capture_pcb_drc_exclusion_report_source_scan(
        root,
        config,
        source_hashes,
    )
    assert exclusion_scan.exclusion_list_present is True
    assert exclusion_scan.exclusions == ()
    validate_pcb_drc_exclusion_report_sources(
        findings=(),
        source_scan=exclusion_scan,
        source_hashes=source_hashes,
        report_status="PASS",
        schema_version="65",
        findings_complete=True,
    )


def test_failed_capture_cannot_be_reported_as_clean_or_unblocked(tmp_path: Path) -> None:
    root, config, _source_hashes = _project(tmp_path)
    scan = capture_pcb_drc_exclusion_report_source_scan(root, config, {})

    assert scan.state == "MISSING_FROM_SOURCE_INVENTORY"
    validate_pcb_drc_exclusion_report_sources(
        findings=(),
        source_scan=scan,
        source_hashes={},
        report_status="BLOCKED",
        schema_version="65",
        findings_complete=True,
    )
    with pytest.raises(ValueError, match="requires a blocked report"):
        validate_pcb_drc_exclusion_report_sources(
            findings=(),
            source_scan=scan,
            source_hashes={},
            report_status="REVIEW",
            schema_version="65",
            findings_complete=True,
        )
