"""Retained power-input-only findings reject altered native membership."""

import pytest

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_connectivity_snapshot import capture_connectivity_snapshot
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_power_input_groups import (
    validate_power_input_group_findings,
)
from tests.design_lint_fixtures.power_input_groups import power_input_group_netlist

RULE_ID = "component.power_inputs_without_source_peer"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_saved_group_rejects_changed_native_membership():
    observed = power_input_group_netlist()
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
    validate_power_input_group_findings(snapshot, (finding,))
    altered = finding.model_copy(
        update={"evidence": {**finding.evidence, "inputs": ("U1.1", "U3.1")}}
    )
    with pytest.raises(ValueError, match="native net membership"):
        validate_power_input_group_findings(snapshot, (altered,))
    with pytest.raises(ValueError, match="unique nets"):
        validate_power_input_group_findings(snapshot, (finding, finding))
    metadata = snapshot.pin_metadata["U1.1"].model_copy(update={"electrical_type": "passive"})
    changed = snapshot.model_copy(
        update={"pin_metadata": {**snapshot.pin_metadata, "U1.1": metadata}}
    )
    with pytest.raises(ValueError, match="input metadata"):
        validate_power_input_group_findings(changed, (finding,))
