"""Mapped I2C address findings must match retained coverage."""

import pytest

from kicad_tooling.hwrepo.design_lint_i2c_candidates import i2c_address_candidates
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.i2c_address_models import (
    I2cAddressCoverageReport,
    I2cResponderAddressCoverageEntry,
)
from tests.design_lint_finding_support import canonical_finding

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="bus.i2c_address_mismatch"),
    pytest.mark.design_lint_rule(rule_id="bus.i2c_address_collision"),
]


def test_address_mismatch_and_collision_evidence_reconcile() -> None:
    digest = "a" * 64
    entries = tuple(
        I2cResponderAddressCoverageEntry(
            reference=ref,
            segment_id="main",
            status="COMPLETE",
            mode="strapped",
            expected_symbol="Synthetic:Responder",
            observed_symbol="Synthetic:Responder",
            sda_pin=f"{ref}.1",
            scl_pin=f"{ref}.2",
            sda_nets=("SDA",),
            scl_nets=("SCL",),
            expected_address=expected,
            observed_address=0x50,
            basis="Synthetic address",
        )
        for ref, expected in (("U1", 0x51), ("U2", 0x50))
    )
    coverage = I2cAddressCoverageReport(status="COMPLETE", netlist_sha256=digest, entries=entries)
    candidates = i2c_address_candidates(coverage)
    assert {item.rule_id for item in candidates} == {
        "bus.i2c_address_mismatch",
        "bus.i2c_address_collision",
    }
    from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding

    findings = tuple(
        canonical_finding(
            DesignLintFinding(
                rule_id=item.rule_id,
                fingerprint=str(index) * 64,
                subject=item.subject,
                message=item.message,
                evidence=item.evidence,
                mode="review",
                disposition="OPEN",
            )
        )
        for index, item in enumerate(candidates, start=1)
    )
    report = DesignLintReport(
        status="REVIEW",
        project_id="synthetic",
        netlist_sha256=digest,
        i2c_address_coverage=coverage,
        findings=findings,
    )
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report
    altered = findings[0].model_copy(update={"evidence": {"segment": ("other",)}})
    for changed in ((altered, *findings[1:]), findings[1:]):
        with pytest.raises(ValueError, match="findings must match source-bound coverage rows"):
            DesignLintReport.model_validate({**report.model_dump(), "findings": changed})
