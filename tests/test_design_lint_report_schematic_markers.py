"""Reject altered source-marker evidence in retained reports."""

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_fingerprint import design_lint_fingerprint
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport

pytestmark = [pytest.mark.design_lint, pytest.mark.schematic_lint, pytest.mark.evidence_lint]


def _finding() -> DesignLintFinding:
    rule = "schematic.orphan_junction"
    subject = "/root: marker"
    evidence = {
        "scan_state": ("complete",),
        "schematic": ("root.kicad_sch",),
        "schematic_sha256": ("a" * 64,),
        "schematic_tree_sha256": ("b" * 64,),
        "junction_uuid": ("marker",),
    }
    return DesignLintFinding(
        rule_id=rule,
        subject=subject,
        evidence=evidence,
        fingerprint=design_lint_fingerprint(rule, subject, evidence),
        message="Review marker",
        mode="review",
        disposition="OPEN",
    )


def _report(finding: DesignLintFinding, digest: str = "a" * 64) -> DesignLintReport:
    return DesignLintReport(
        status="REVIEW",
        project_id="synthetic",
        source_hashes={"root.kicad_sch": digest},
        findings=(finding,),
    )


def test_marker_report_accepts_bound_evidence() -> None:
    assert _report(_finding()).findings == (_finding(),)


def test_marker_report_rejects_changed_identity() -> None:
    finding = _finding().model_copy(update={"subject": "/root: changed"})
    with pytest.raises(ValueError, match="fingerprint"):
        _report(finding)


def test_marker_report_rejects_detached_source() -> None:
    with pytest.raises(ValueError, match="source inventory"):
        _report(_finding(), digest="c" * 64)


def test_incomplete_marker_keeps_unavailable_source_evidence() -> None:
    original = _finding()
    evidence = {"scan_state": ("incomplete",), "schematic": ("root.kicad_sch",)}
    finding = original.model_copy(
        update={
            "evidence": evidence,
            "fingerprint": design_lint_fingerprint(original.rule_id, original.subject, evidence),
        }
    )
    assert _report(finding, digest="c" * 64).findings == (finding,)
