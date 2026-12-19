"""Exercise source-marker rules through verify and check-all."""

from collections.abc import Callable
from pathlib import Path
from typing import Literal

import pytest

from tests.test_schematic_duplicate_no_connects import duplicate_no_connect_fixture
from tests.test_schematic_named_single_pin_nets import singleton_fixture
from tests.test_schematic_object_identity import identity_fixture
from tests.test_schematic_orphan_junctions import junction_fixture
from tests.verify_component_peer_gate_support import (
    ProjectGate,
    create_component_peer_lint_project,
    run_component_peer_lint_gate,
    set_component_peer_rule_policy,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.schematic_hierarchy_lint,
    pytest.mark.rule_gate_integrity,
    pytest.mark.template_checkout,
]


@pytest.mark.parametrize(
    ("rule", "fixture"),
    [
        pytest.param(
            "schematic.object_uuid_collision",
            identity_fixture,
            marks=pytest.mark.design_lint_rule(rule_id="schematic.object_uuid_collision"),
        ),
        pytest.param(
            "schematic.duplicate_no_connect",
            duplicate_no_connect_fixture,
            marks=pytest.mark.design_lint_rule(rule_id="schematic.duplicate_no_connect"),
        ),
        pytest.param(
            "schematic.orphan_junction",
            junction_fixture,
            marks=pytest.mark.design_lint_rule(rule_id="schematic.orphan_junction"),
        ),
    ],
)
@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("mode", ("review", "block"))
def test_marker_reaches_project_gates(
    tmp_path: Path,
    rule: str,
    fixture: Callable[[Path], dict[str, str]],
    gate: ProjectGate,
    mode: Literal["review", "block"],
) -> None:
    project = create_component_peer_lint_project(tmp_path / "repository")
    directory = project / "examples/projects/controller/kicad"
    fixture(directory)
    (directory / "root.kicad_sch").replace(directory / "controller.kicad_sch")
    set_component_peer_rule_policy(project, rule_id=rule, mode=mode, reason="Synthetic")
    report = run_component_peer_lint_gate(
        project,
        rule_id=rule,
        gate=gate,
        observed=singleton_fixture(),
        preserve_contract_metadata=True,
        output_name=f"marker-{gate}-{mode}",
        require_peer_pin_coverage=False,
    )
    (finding,) = (item for item in report.findings if item.rule_id == rule)
    assert finding.mode == mode
    assert finding.disposition == "OPEN"
    assert finding.evidence["schematic_sha256"]
