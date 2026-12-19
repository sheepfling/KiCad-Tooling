"""Retained input/output findings reject changed native evidence."""

import pytest

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_connectivity_snapshot import capture_connectivity_snapshot
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_power_signal_driver import (
    validate_supply_signal_drivers,
)
from tests.design_lint_fixtures.power_output_groups import supply_signal_netlist

RULE_ID = "component.power_input_on_signal_driver"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_supply_signal_driver_rejects_changed_native_evidence():
    observed = supply_signal_netlist()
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
    validate_supply_signal_drivers(snapshot, (finding,))
    bad = finding.model_copy(update={"evidence": {**finding.evidence, "net": ("OTHER",)}})
    with pytest.raises(ValueError, match="native connectivity"):
        validate_supply_signal_drivers(snapshot, (bad,))
    with pytest.raises(ValueError, match="distinct ordered pins"):
        validate_supply_signal_drivers(snapshot, (finding, finding))
    metadata = snapshot.pin_metadata["U2.1"].model_copy(update={"electrical_type": "passive"})
    changed = snapshot.model_copy(
        update={"pin_metadata": {**snapshot.pin_metadata, "U2.1": metadata}}
    )
    with pytest.raises(ValueError, match="native connectivity and types"):
        validate_supply_signal_drivers(changed, (finding,))
