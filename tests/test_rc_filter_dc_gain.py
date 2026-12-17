"""Verify authored loaded RC DC gain limits."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import ContractCoachReport, DesignLintPolicy
from kicad_tooling.hwrepo.rc_filter_models import RcFilterTerminations
from kicad_tooling.hwrepo.rc_filters import scan_rc_filter_map
from tests.test_rc_filters import rc_filter_map, rc_filter_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="filter.rc_corner_mismatch"),
]


@pytest.mark.parametrize("minimum,expected", [(0.4, "COMPLETE"), (0.6, "OUT_OF_RANGE")])
def test_loaded_dc_gain_window(minimum: float, expected: str) -> None:
    mapping = rc_filter_map()
    (item,) = mapping.filters
    term = RcFilterTerminations(
        source_minimum_ohms=0,
        source_maximum_ohms=0,
        load_minimum_ohms=1000,
        load_maximum_ohms=1000,
        basis="Synthetic load",
    )
    item = item.model_copy(
        update={
            "resistor_tolerance_percent": 1,
            "capacitor_tolerance_percent": 1,
            "tolerance_basis": "Synthetic tolerances",
            "terminations": term,
            "minimum_dc_gain": minimum,
            "maximum_dc_gain": 1.0,
            "dc_gain_basis": "Synthetic gain window",
            "maximum_target_corner_hz": 4000,
        }
    )
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-rc",
        observed=rc_filter_netlist(),
        netlist_sha256="a" * 64,
    )
    result = evaluate(
        "synthetic-rc",
        coach,
        DesignLintPolicy(rc_filter_map=mapping.model_copy(update={"filters": (item,)})),
    )
    (entry,) = result.rc_filter_coverage.entries
    assert entry.status == expected
    assert entry.loaded_dc_gain_minimum == pytest.approx(1000 / 2010)
    assert entry.loaded_dc_gain_maximum == pytest.approx(1000 / 1990)
    if expected == "OUT_OF_RANGE":
        finding = next(f for f in result.findings if f.rule_id == "filter.rc_corner_mismatch")
        assert finding.evidence["dc_gain_basis"] == ("Synthetic gain window",)


def test_gain_requires_termination_and_complete_bounds() -> None:
    item = rc_filter_map().filters[0]
    with pytest.raises(ValidationError, match="DC gain requires"):
        type(item).model_validate({**item.model_dump(), "minimum_dc_gain": 0.5})


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_gain_window_reaches_project_gates(tmp_path, gate: str) -> None:
    from kicad_tooling.hwrepo.contracts import read_model, write_model
    from kicad_tooling.hwrepo.project_models import ProjectTestContract
    from tests.verify_component_peer_gate_support import (
        create_component_peer_lint_project,
        run_component_peer_lint_gate,
    )

    project = create_component_peer_lint_project(tmp_path / "repository")
    path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(path, ProjectTestContract)
    mapping = rc_filter_map()
    (item,) = mapping.filters
    term = RcFilterTerminations(
        source_minimum_ohms=0,
        source_maximum_ohms=0,
        load_minimum_ohms=1000,
        load_maximum_ohms=1000,
        basis="Synthetic load",
    )
    item = item.model_copy(
        update={
            "resistor_tolerance_percent": 1,
            "capacitor_tolerance_percent": 1,
            "tolerance_basis": "Synthetic tolerances",
            "terminations": term,
            "minimum_dc_gain": 0.6,
            "maximum_dc_gain": 1.0,
            "dc_gain_basis": "Synthetic gain window",
            "maximum_target_corner_hz": 4000,
        }
    )
    policy = (contract.design_lint or DesignLintPolicy()).model_copy(
        update={"rc_filter_map": mapping.model_copy(update={"filters": (item,)})}
    )
    write_model(path, contract.model_copy(update={"design_lint": policy}))
    result = run_component_peer_lint_gate(
        project,
        rule_id="filter.rc_corner_mismatch",
        gate=gate,
        observed=rc_filter_netlist(),
        output_name=f"gain-{gate}",
        require_peer_pin_coverage=False,
        preserve_contract_metadata=True,
    )
    finding = next(f for f in result.findings if f.rule_id == "filter.rc_corner_mismatch")
    assert finding.evidence["dc_gain_basis"] == ("Synthetic gain window",)
    assert result.rc_filter_coverage.netlist_sha256 == result.netlist_sha256


@pytest.mark.parametrize(
    ("value", "expected"),
    (("1k", "COMPLETE"), ("1000." + "0" * 65 + "1R", "OUT_OF_RANGE")),
)
def test_loaded_gain_compares_exact_resistance(value: str, expected: str) -> None:
    mapping = rc_filter_map()
    (item,) = mapping.filters
    item = item.model_copy(
        update={
            "resistor_tolerance_percent": 1,
            "capacitor_tolerance_percent": 1,
            "tolerance_basis": "Synthetic tolerances",
            "terminations": RcFilterTerminations(
                source_minimum_ohms=0,
                source_maximum_ohms=0,
                load_minimum_ohms=1010,
                load_maximum_ohms=1010,
                basis="Synthetic load",
            ),
            "minimum_dc_gain": 0.5,
            "maximum_dc_gain": 1.0,
            "dc_gain_basis": "Synthetic gain window",
            "maximum_target_corner_hz": 4000,
        }
    )
    (entry,) = scan_rc_filter_map(
        mapping.model_copy(update={"filters": (item,)}),
        rc_filter_netlist(resistor_value=value),
        "a" * 64,
    ).entries
    assert entry.status == expected
    assert entry.loaded_dc_gain_minimum == 0.5
