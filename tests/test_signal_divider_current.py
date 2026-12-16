"""Check signed receiver current in mapped signal dividers."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_signal_divider_evidence import (
    SignalDividerFindingEvidence,
    project_signal_divider_evidence,
)
from kicad_tooling.hwrepo.project_models import ProjectTestContract
from kicad_tooling.hwrepo.signal_divider_models import SignalDividerInputCurrent
from kicad_tooling.hwrepo.signal_dividers import scan_signal_divider_map
from kicad_tooling.hwrepo.voltage_divider_math import loaded_divider_exact_range
from tests.design_lint_fixtures.signal_divider import signal_divider_map, signal_divider_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.design_lint_rule(rule_id="interface.signal_divider_input_range_mismatch"),
]


def test_signed_current_and_tolerance_corners() -> None:
    low, high = loaded_divider_exact_range(10, 10, 1000, 1000, 0, 0, -0.001, 0.001)
    assert float(low) == 4.5
    assert float(high) == 5.5
    low, high = loaded_divider_exact_range(10, 10, 1000, 1000, 10, 10, 0, 0)
    assert float(low) == 4.5
    assert float(high) == 5.5


def test_receiver_current_reaches_source_bound_finding() -> None:
    mapping = signal_divider_map()
    (requirement,) = mapping.dividers
    current = SignalDividerInputCurrent(minimum_a=0.01, maximum_a=0.01, basis="Synthetic leakage")
    mapping = mapping.model_copy(
        update={"dividers": (requirement.model_copy(update={"input_current": current}),)}
    )
    coverage = scan_signal_divider_map(mapping, signal_divider_netlist(), "a" * 64)
    (entry,) = coverage.entries
    assert entry.status == "OUT_OF_RANGE"
    assert entry.calculated_loaded_input_minimum_v is not None
    projection = project_signal_divider_evidence(SignalDividerFindingEvidence(coverage, entry))
    assert projection.evidence["input_current_basis"] == ("Synthetic leakage",)
    assert "calculated_loaded_input_range_v" in projection.evidence


@pytest.mark.parametrize("low,high", [(1, 0), (float("nan"), 0), (0, float("inf"))])
def test_invalid_current_bounds_are_rejected(low: float, high: float) -> None:
    with pytest.raises(ValidationError):
        SignalDividerInputCurrent(minimum_a=low, maximum_a=high, basis="Synthetic limits")


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_current_bounds_reach_project_gates(tmp_path, gate: str) -> None:
    from tests.verify_component_peer_gate_support import (
        create_component_peer_lint_project,
        run_component_peer_lint_gate,
    )

    project = create_component_peer_lint_project(tmp_path / "repository")
    path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(path, ProjectTestContract)
    mapping = signal_divider_map()
    (divider,) = mapping.dividers
    divider = divider.model_copy(
        update={
            "input_current": SignalDividerInputCurrent(
                minimum_a=1e-5, maximum_a=1e-5, basis="Synthetic receiver leakage"
            )
        }
    )
    policy = contract.design_lint or DesignLintPolicy()
    policy = policy.model_copy(
        update={"signal_divider_map": mapping.model_copy(update={"dividers": (divider,)})}
    )
    write_model(path, contract.model_copy(update={"design_lint": policy}))
    result = run_component_peer_lint_gate(
        project,
        rule_id="interface.signal_divider_input_range_mismatch",
        gate=gate,
        observed=signal_divider_netlist(),
        output_name=f"current-{gate}",
        require_peer_pin_coverage=False,
        preserve_contract_metadata=True,
    )
    finding = next(
        f for f in result.findings if f.rule_id == "interface.signal_divider_input_range_mismatch"
    )
    assert finding.evidence["input_current_basis"] == ("Synthetic receiver leakage",)
    assert result.signal_divider_coverage.netlist_sha256 == result.netlist_sha256
