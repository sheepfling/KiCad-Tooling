"""Exercise net-name collision review through project verification gates."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.models import DesignLintIgnore, NetlistContract
from tests.test_schematic_net_name_collisions import net_name_collision_fixture
from tests.verify_component_peer_gate_support import (
    ProjectGate,
    create_component_peer_lint_project,
    run_component_peer_lint_gate,
    set_component_peer_rule_policy,
)

RULE_ID = "schematic.net_name_spelling_collision"

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    return create_component_peer_lint_project(tmp_path / "repository")


def _observed() -> NetlistContract:
    observed = net_name_collision_fixture()
    return observed.model_copy(
        update={
            "component_symbols": {"U1": "Synthetic:One", "U2": "Synthetic:Two"},
            "component_pin_numbers": {"U1": ("1", "2"), "U2": ("1",)},
            "pin_functions": {"U1.1": "A", "U1.2": "B", "U2.1": "A"},
            "pin_electrical_types": {"U1.1": "passive", "U1.2": "passive", "U2.1": "passive"},
        }
    )


def _run(project: Path, gate: ProjectGate, observed: NetlistContract, name: str):
    return run_component_peer_lint_gate(
        project,
        rule_id=RULE_ID,
        gate=gate,
        observed=observed,
        output_name=name,
        require_peer_pin_coverage=False,
        preserve_contract_metadata=True,
    )


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    "mode,status,disposition",
    ((None, "REVIEW", "OPEN"), ("block", "FAIL", "OPEN"), ("off", "PASS", "RULE_OFF")),
)
def test_net_name_collision_project_policy(
    synthetic_project: Path, gate: ProjectGate, mode, status: str, disposition: str
) -> None:
    if mode is not None:
        set_component_peer_rule_policy(
            synthetic_project, rule_id=RULE_ID, mode=mode, reason="Synthetic naming decision"
        )
    report = _run(synthetic_project, gate, _observed(), f"net-name-{gate}-{mode}")
    (finding,) = (item for item in report.findings if item.rule_id == RULE_ID)
    assert finding.disposition == disposition
    assert finding.evidence == {"net:RETURN": ("U1.1",), "net:return": ("U2.1",)}
    if mode == "off":
        # Other independently enabled rules can still require review.
        assert report.status in {"PASS", "REVIEW"}
    else:
        assert report.status == status


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_net_name_collision_exact_ignore_reopens(
    synthetic_project: Path, gate: ProjectGate
) -> None:
    baseline = _run(synthetic_project, "verify", _observed(), "net-name-baseline")
    (finding,) = (item for item in baseline.findings if item.rule_id == RULE_ID)
    set_component_peer_rule_policy(
        synthetic_project,
        rule_id=RULE_ID,
        mode="review",
        reason="Synthetic naming decision",
        ignores=(
            DesignLintIgnore(
                rule_id=RULE_ID, fingerprint=finding.fingerprint, reason="Reviewed separation"
            ),
        ),
    )
    ignored = _run(synthetic_project, gate, _observed(), f"net-name-ignored-{gate}")
    assert (
        next(item for item in ignored.findings if item.rule_id == RULE_ID).disposition == "IGNORED"
    )
    changed = _observed().model_copy(update={"nets": {"RETURN": ("U1.2",), "return": ("U2.1",)}})
    reopened = _run(synthetic_project, gate, changed, f"net-name-reopened-{gate}")
    assert next(item for item in reopened.findings if item.rule_id == RULE_ID).disposition == "OPEN"
