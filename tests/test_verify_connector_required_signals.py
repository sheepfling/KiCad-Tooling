"""Reviewed signal pin assignments reach project verification gates."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import ProjectTestContract
from tests.verify_connector_return_distribution_support import (
    CONTRACT_PATH,
    create_project,
    gate_report,
)

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.design_lint_rule(rule_id="connector.return_distribution"),
]


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("expected", ("USB1_DP", "MISSING"))
def test_required_signal_pin_reaches_gates(tmp_path: Path, gate: str, expected: str) -> None:
    root = create_project(tmp_path / "repository", maximum_ratio=2, split_return=False)
    path = root / CONTRACT_PATH
    contract = read_model(path, ProjectTestContract)
    policy = contract.design_lint
    assert policy is not None and policy.connector_return_distribution_map is not None
    mapping = policy.connector_return_distribution_map
    requirement = mapping.requirements[0].model_copy(
        update={"required_signal_pin_nets": {"1": expected}}
    )
    updated = policy.model_copy(
        update={
            "connector_return_distribution_map": mapping.model_copy(
                update={"requirements": (requirement,)}
            )
        }
    )
    write_model(path, contract.model_copy(update={"design_lint": updated}))
    report = gate_report(gate, root, f"signal-assignment-{gate}-{expected}")
    findings = tuple(f for f in report.findings if f.rule_id == "connector.return_distribution")
    assert len(findings) == (2 if expected == "USB1_DP" else 3)
    for finding in findings:
        assert finding.evidence["signal_pin_net_mismatches"]
        assert finding.evidence["required_signal_observed_nets"]
