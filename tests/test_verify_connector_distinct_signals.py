"""Distinct signal-net requirements reach project verification gates."""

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
@pytest.mark.parametrize("minimum", (2, 3))
def test_distinct_signals_reach_gates(tmp_path: Path, gate: str, minimum: int) -> None:
    root = create_project(tmp_path / "repository", maximum_ratio=2, split_return=False)
    path = root / CONTRACT_PATH
    contract = read_model(path, ProjectTestContract)
    policy = contract.design_lint
    assert policy is not None and policy.connector_return_distribution_map is not None
    mapping = policy.connector_return_distribution_map
    requirement = mapping.requirements[0].model_copy(
        update={"minimum_distinct_signal_nets": minimum}
    )
    updated = policy.model_copy(
        update={
            "connector_return_distribution_map": mapping.model_copy(
                update={"requirements": (requirement,)}
            )
        }
    )
    write_model(path, contract.model_copy(update={"design_lint": updated}))
    report = gate_report(gate, root, f"distinct-signals-{gate}-{minimum}")
    findings = tuple(f for f in report.findings if f.rule_id == "connector.return_distribution")
    assert len(findings) == (3 if minimum == 3 else 0)
    for finding in findings:
        assert finding.evidence["minimum_distinct_signal_nets"] == (str(minimum),)
        assert any("Distinct signal nets" in issue for issue in finding.evidence["issues"])
