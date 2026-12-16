"""Retained power-input singleton findings reject changed native evidence."""

import pytest

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_connectivity_snapshot import capture_connectivity_snapshot
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_power_singleton import (
    validate_power_singleton_findings,
)
from tests.design_lint_fixtures.power_singleton import power_singleton_netlist

RULE_ID = "component.power_input_without_physical_peer"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_saved_singleton_rejects_changed_native_evidence():
    observed = power_singleton_netlist(("PWR1.1",))
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic",
        observed=observed,
        netlist_sha256="a" * 64,
    )
    report = evaluate("synthetic", coach, DesignLintPolicy())
    finding = next(f for f in report.findings if f.rule_id == RULE_ID)
    snapshot = capture_connectivity_snapshot(
        "synthetic", observed, {"source.kicad_sch": "b" * 64}, "a" * 64, "10.0.0", "synthetic"
    )
    validate_power_singleton_findings(snapshot, (finding,))
    changed = finding.model_copy(update={"evidence": {**finding.evidence, "net": ("OTHER",)}})
    with pytest.raises(ValueError, match="native connectivity"):
        validate_power_singleton_findings(snapshot, (changed,))
    with pytest.raises(ValueError, match="unique pins"):
        validate_power_singleton_findings(snapshot, (finding, finding))
    metadata = snapshot.pin_metadata["U1.1"].model_copy(update={"electrical_type": "passive"})
    altered = snapshot.model_copy(
        update={"pin_metadata": {**snapshot.pin_metadata, "U1.1": metadata}}
    )
    with pytest.raises(ValueError, match="power-input metadata"):
        validate_power_singleton_findings(altered, (finding,))
