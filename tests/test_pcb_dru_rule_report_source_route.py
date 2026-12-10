"""Replay catalogued custom DRC findings from retained source scans."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from kicad_tooling.hwrepo.design_lint_finding_identity import candidate_fingerprint
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_report_pcb_dru_rule_source_validation import (
    validate_pcb_dru_rule_report_sources,
)
from kicad_tooling.hwrepo.design_lint_report_status_models import (
    ProjectInspectionAbortEvidence,
    ReportStatusBasis,
    ReportStatusCause,
)
from kicad_tooling.hwrepo.design_lint_types import Candidate
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.pcb_dru_rule_report_source_capture import (
    capture_pcb_dru_rule_report_source_scan,
)
from kicad_tooling.hwrepo.pcb_dru_rule_report_source_service import (
    pcb_dru_rule_candidates_from_report_source,
)
from kicad_tooling.hwrepo.pcb_dru_rule_review import (
    custom_drc_casefold_rule_name_collision_candidates,
    custom_drc_conflicting_severity_candidates,
    custom_drc_duplicate_rule_name_candidates,
    custom_drc_rule_without_constraint_candidates,
    excluded_custom_drc_rule_candidates,
    ignored_custom_drc_rule_candidates,
    text_variable_custom_drc_rule_candidates,
)
from kicad_tooling.hwrepo.project_models import ProjectConfig, ProjectKind

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
]

PROJECT_PATH = "projects/controller.kicad_pro"
RULES_PATH = "projects/controller.kicad_dru"
BOARD_PATH = "projects/controller.kicad_pcb"
ORDINARY_RULES = """(version 1)
(rule "Ignored" (severity ignore) (constraint edge_clearance (min 1mm)))
(rule "Excluded" (severity exclusion) (constraint edge_clearance (min 1mm)))
(rule "Constrained" (constraint edge_clearance (min 1mm)))
(rule "Duplicate" (constraint edge_clearance (min 1mm)))
(rule "Duplicate" (constraint edge_clearance (min 1mm)))
(rule "USB" (constraint edge_clearance (min 1mm)))
(rule "usb" (constraint edge_clearance (min 1mm)))
(rule "Conflict" (severity error) (severity warning) (constraint edge_clearance (min 1mm)))
(rule "Unconstrained")
"""
VARIABLE_RULES = """(version 1)
(rule "Variable${" (constraint edge_clearance (min 1mm)))
(rule "Ignored" (severity ignore) (constraint edge_clearance (min 1mm)))
"""


def _project(
    tmp_path: Path,
    rules_text: str,
) -> tuple[Path, ProjectConfig, dict[str, str]]:
    root = tmp_path / "repository"
    files = {
        PROJECT_PATH: b"{}",
        RULES_PATH: rules_text.encode(),
        BOARD_PATH: b"(kicad_pcb (version 20241229))",
    }
    source_hashes: dict[str, str] = {}
    for relative, content in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        source_hashes[relative] = digest(path)
    config = cast(
        ProjectConfig,
        SimpleNamespace(
            kind=ProjectKind.PCB,
            project=PROJECT_PATH,
            kicad_version="10.0.5",
        ),
    )
    return root, config, source_hashes


def _live_candidates(
    root: Path,
    config: ProjectConfig,
    source_hashes: dict[str, str],
) -> tuple[Candidate, ...]:
    return (
        *ignored_custom_drc_rule_candidates(root, config, source_hashes),
        *excluded_custom_drc_rule_candidates(root, config, source_hashes),
        *text_variable_custom_drc_rule_candidates(root, config, source_hashes),
        *custom_drc_rule_without_constraint_candidates(root, config, source_hashes),
        *custom_drc_duplicate_rule_name_candidates(root, config, source_hashes),
        *custom_drc_casefold_rule_name_collision_candidates(root, config, source_hashes),
        *custom_drc_conflicting_severity_candidates(root, config, source_hashes),
    )


def _finding(candidate: Candidate) -> DesignLintFinding:
    return DesignLintFinding(
        rule_id=candidate.rule_id,
        fingerprint=candidate_fingerprint(candidate),
        subject=candidate.subject,
        message=candidate.message,
        evidence=candidate.evidence,
        mode="review",
        disposition="OPEN",
    )


def test_retained_scan_replays_all_non_variable_rule_families(tmp_path: Path) -> None:
    root, config, source_hashes = _project(tmp_path, ORDINARY_RULES)
    scan = capture_pcb_dru_rule_report_source_scan(root, config, source_hashes)

    retained = pcb_dru_rule_candidates_from_report_source(scan)

    assert {candidate.rule_id for candidate in retained} == {
        "pcb.custom_drc_rule_ignored",
        "pcb.custom_drc_rule_excluded",
        "pcb.custom_drc_rule_without_constraint",
        "pcb.custom_drc_duplicate_rule_name",
        "pcb.custom_drc_casefold_rule_name_collision",
        "pcb.custom_drc_conflicting_severities",
    }
    assert retained == _live_candidates(root, config, source_hashes)
    validate_pcb_dru_rule_report_sources(
        findings=tuple(_finding(candidate) for candidate in retained),
        source_scan=scan,
        source_hashes=source_hashes,
        report_status="REVIEW",
        schema_version="64",
        findings_complete=True,
    )


def test_text_variable_marker_is_retained_even_without_a_closed_name(tmp_path: Path) -> None:
    root, config, source_hashes = _project(tmp_path, VARIABLE_RULES)

    scan = capture_pcb_dru_rule_report_source_scan(root, config, source_hashes)
    retained = pcb_dru_rule_candidates_from_report_source(scan)

    assert scan.text_variable_marker_present is True
    assert scan.variable_names == ()
    assert scan.project_source is not None
    assert scan.board_source is not None
    assert {candidate.rule_id for candidate in retained} == {
        "pcb.custom_drc_rule_ignored",
        "pcb.custom_drc_text_variable_review",
    }
    assert retained == _live_candidates(root, config, source_hashes)


def test_saved_scan_replay_rejects_tampered_findings_and_source_inventory(
    tmp_path: Path,
) -> None:
    root, config, source_hashes = _project(tmp_path, ORDINARY_RULES)
    scan = capture_pcb_dru_rule_report_source_scan(root, config, source_hashes)
    retained = pcb_dru_rule_candidates_from_report_source(scan)
    findings = tuple(_finding(candidate) for candidate in retained)

    with pytest.raises(ValueError, match="must match the retained rule source scan"):
        validate_pcb_dru_rule_report_sources(
            findings=(),
            source_scan=scan,
            source_hashes=source_hashes,
            report_status="REVIEW",
            schema_version="64",
            findings_complete=True,
        )
    with pytest.raises(ValueError, match="digest must match report source hashes"):
        validate_pcb_dru_rule_report_sources(
            findings=findings,
            source_scan=scan,
            source_hashes={PROJECT_PATH: source_hashes[PROJECT_PATH]},
            report_status="REVIEW",
            schema_version="64",
            findings_complete=True,
        )
    with pytest.raises(ValueError, match="requires a custom PCB DRC source scan"):
        validate_pcb_dru_rule_report_sources(
            findings=findings,
            source_scan=None,
            source_hashes=source_hashes,
            report_status="REVIEW",
            schema_version="64",
            findings_complete=True,
        )


def test_failed_scan_requires_a_blocked_complete_report(tmp_path: Path) -> None:
    root, config, _source_hashes = _project(tmp_path, ORDINARY_RULES)
    failed_scan = capture_pcb_dru_rule_report_source_scan(root, config, {})

    assert failed_scan.state == "MISSING_FROM_SOURCE_INVENTORY"
    validate_pcb_dru_rule_report_sources(
        findings=(),
        source_scan=failed_scan,
        source_hashes={},
        report_status="BLOCKED",
        schema_version="64",
        findings_complete=True,
    )
    with pytest.raises(ValueError, match="requires a blocked report"):
        validate_pcb_dru_rule_report_sources(
            findings=(),
            source_scan=failed_scan,
            source_hashes={},
            report_status="REVIEW",
            schema_version="64",
            findings_complete=True,
        )


def test_schema64_report_round_trips_the_custom_rule_scan(tmp_path: Path) -> None:
    root, config, source_hashes = _project(tmp_path, ORDINARY_RULES)
    scan = capture_pcb_dru_rule_report_source_scan(root, config, source_hashes)
    status_basis = ReportStatusBasis(
        causes=(
            ReportStatusCause(
                code="project_inspection_aborted",
                issue_indexes=(0,),
                project_inspection_abort=ProjectInspectionAbortEvidence(
                    stage="coverage_analysis",
                    exception_kind="ValueError",
                ),
            ),
        )
    )

    report = DesignLintReport(
        schema_version="64",
        status="BLOCKED",
        project_id="synthetic-custom-drc-report",
        source_hashes=source_hashes,
        pcb_dru_rule_report_source_scan=scan,
        status_basis=status_basis,
        issues=("Synthetic blocked report for schema round-trip.",),
    )
    restored = DesignLintReport.model_validate_json(report.model_dump_json(), strict=True)

    assert restored.schema_version == "64"
    assert restored.pcb_dru_rule_report_source_scan == scan
