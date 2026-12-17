"""Verify explicitly bounded RC source and load resistance."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import ContractCoachReport, DesignLintPolicy
from kicad_tooling.hwrepo.rc_filter_models import RcFilterTerminations
from tests.test_rc_filters import rc_filter_map, rc_filter_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="filter.rc_corner_mismatch"),
]


def test_load_resistance_changes_cutoff() -> None:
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
            "terminations": term,
            "resistor_tolerance_percent": 1,
            "capacitor_tolerance_percent": 1,
            "tolerance_basis": "Synthetic tolerances",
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
    assert entry.status == "OUT_OF_RANGE"
    assert entry.loaded_corner_minimum_hz == pytest.approx(
        (1 / 1010 + 1 / 1000) / (2 * 3.141592653589793 * 101e-9)
    )
    assert entry.loaded_corner_maximum_hz == pytest.approx(
        (1 / 990 + 1 / 1000) / (2 * 3.141592653589793 * 99e-9)
    )
    finding = next(f for f in result.findings if f.rule_id == "filter.rc_corner_mismatch")
    assert finding.evidence["termination_basis"] == ("Synthetic load",)


def test_termination_bounds_must_be_ordered_and_positive() -> None:
    with pytest.raises(ValidationError):
        RcFilterTerminations(
            source_minimum_ohms=2,
            source_maximum_ohms=1,
            load_minimum_ohms=0,
            load_maximum_ohms=1,
            basis="Synthetic bounds",
        )


def test_source_resistance_can_lower_cutoff_with_high_impedance_load() -> None:
    mapping = rc_filter_map()
    (item,) = mapping.filters
    term = RcFilterTerminations(
        source_minimum_ohms=1000,
        source_maximum_ohms=1000,
        load_minimum_ohms=1e12,
        load_maximum_ohms=1e12,
        basis="Synthetic source",
    )
    item = item.model_copy(
        update={
            "terminations": term,
            "resistor_tolerance_percent": 1,
            "capacitor_tolerance_percent": 1,
            "tolerance_basis": "Synthetic tolerances",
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
    assert entry.status == "OUT_OF_RANGE"
    assert entry.loaded_corner_minimum_hz == pytest.approx(
        (1 / 2010 + 1 / 1e12) / (2 * 3.141592653589793 * 101e-9)
    )


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_terminations_reach_project_gates(tmp_path, gate: str) -> None:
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
    mapping = mapping.model_copy(
        update={
            "filters": (
                item.model_copy(
                    update={
                        "terminations": term,
                        "resistor_tolerance_percent": 1,
                        "capacitor_tolerance_percent": 1,
                        "tolerance_basis": "Synthetic tolerances",
                    }
                ),
            )
        }
    )
    policy = (contract.design_lint or DesignLintPolicy()).model_copy(
        update={"rc_filter_map": mapping}
    )
    write_model(path, contract.model_copy(update={"design_lint": policy}))
    result = run_component_peer_lint_gate(
        project,
        rule_id="filter.rc_corner_mismatch",
        gate=gate,
        observed=rc_filter_netlist(),
        output_name=f"termination-{gate}",
        require_peer_pin_coverage=False,
        preserve_contract_metadata=True,
    )
    finding = next(f for f in result.findings if f.rule_id == "filter.rc_corner_mismatch")
    assert finding.evidence["termination_basis"] == ("Synthetic load",)
    assert result.rc_filter_coverage.netlist_sha256 == result.netlist_sha256
