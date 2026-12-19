"""Exercise net label spelling review through project verification gates."""

from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.models import DesignLintIgnore, NetlistContract
from tests.test_schematic_named_single_pin_nets import singleton_fixture
from tests.verify_component_peer_gate_support import (
    ProjectGate,
    create_component_peer_lint_project,
    run_component_peer_lint_gate,
    set_component_peer_rule_policy,
)

RULE_ID = "schematic.net_label_typo"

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
    return singleton_fixture().model_copy(
        update={
            "nets": {"DATA_READY": ("J1.1",), "DATA_REDAY": ("U1.1",)},
            "pin_functions": {"J1.1": "DATA", "J1.2": "RETURN", "U1.1": "RETURN"},
            "pin_electrical_types": {"J1.1": "passive", "J1.2": "passive", "U1.1": "passive"},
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
    "mode,disposition",
    ((None, "RULE_OFF"), ("review", "OPEN"), ("block", "OPEN"), ("off", "RULE_OFF")),
)
def test_typo_policy_reaches_project_gates(
    synthetic_project: Path,
    gate: ProjectGate,
    mode: Literal["review", "block", "off"] | None,
    disposition: str,
) -> None:
    if mode is not None:
        set_component_peer_rule_policy(
            synthetic_project, rule_id=RULE_ID, mode=mode, reason="Synthetic scope decision"
        )
    report = _run(synthetic_project, gate, _observed(), f"singleton-{gate}-{mode}")
    (finding,) = (item for item in report.findings if item.rule_id == RULE_ID)
    assert finding.mode == (mode or "off")
    assert finding.disposition == disposition
    assert finding.evidence == {"net:DATA_READY": ("J1.1",), "net:DATA_REDAY": ("U1.1",)}
    if mode == "block":
        assert report.status == "FAIL"


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_typo_exact_ignore_reopens_after_pin_change(
    synthetic_project: Path, gate: ProjectGate
) -> None:
    set_component_peer_rule_policy(
        synthetic_project, rule_id=RULE_ID, mode="review", reason="Synthetic scope decision"
    )
    baseline = _run(synthetic_project, "verify", _observed(), "singleton-baseline")
    (finding,) = (item for item in baseline.findings if item.rule_id == RULE_ID)
    set_component_peer_rule_policy(
        synthetic_project,
        rule_id=RULE_ID,
        mode="review",
        reason="Synthetic scope decision",
        ignores=(
            DesignLintIgnore(rule_id=RULE_ID, fingerprint=finding.fingerprint, reason="External"),
        ),
    )
    ignored = _run(synthetic_project, gate, _observed(), f"singleton-ignored-{gate}")
    assert (
        next(item for item in ignored.findings if item.rule_id == RULE_ID).disposition == "IGNORED"
    )
    observed = _observed().model_copy(
        update={"nets": {"DATA_READY": ("J1.2",), "DATA_REDAY": ("U1.1",)}}
    )
    reopened = _run(synthetic_project, gate, observed, f"singleton-reopened-{gate}")
    assert next(item for item in reopened.findings if item.rule_id == RULE_ID).disposition == "OPEN"
