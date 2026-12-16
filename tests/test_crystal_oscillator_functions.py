"""Check authored oscillator pin functions against native metadata."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import ContractCoachReport, DesignLintPolicy
from tests.test_crystal_networks import crystal_map, crystal_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="oscillator.crystal_load_network_mismatch"),
]


@pytest.mark.parametrize(
    ("functions", "status"),
    (
        ({"U1.1": "XTAL_IN", "U1.2": "XTAL_OUT"}, "COMPLETE"),
        ({"U1.1": "XTAL_OUT", "U1.2": "XTAL_IN"}, "INCOMPLETE"),
        ({"U1.1": "XTAL_IN"}, "INCOMPLETE"),
    ),
)
def test_oscillator_functions_are_source_bound(functions, status) -> None:
    mapping = crystal_map()
    (network,) = mapping.networks
    network = network.model_copy(
        update={
            "expected_oscillator_input_function": "XTAL_IN",
            "expected_oscillator_output_function": "XTAL_OUT",
        }
    )
    observed = crystal_netlist().model_copy(update={"pin_functions": functions})
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-crystal",
        observed=observed,
        netlist_sha256="a" * 64,
    )
    report = evaluate(
        "synthetic-crystal",
        coach,
        DesignLintPolicy(crystal_network_map=mapping.model_copy(update={"networks": (network,)})),
    )
    (entry,) = report.crystal_network_coverage.entries
    assert entry.status == status
    assert entry.observed_oscillator_functions == functions
    if status == "INCOMPLETE":
        finding = next(
            f for f in report.findings if f.rule_id == "oscillator.crystal_load_network_mismatch"
        )
        assert finding.evidence["expected_oscillator_functions"] == (
            "U1.1=XTAL_IN",
            "U1.2=XTAL_OUT",
        )


def test_oscillator_functions_require_both() -> None:
    network = crystal_map().networks[0]
    with pytest.raises(ValidationError, match="functions must be supplied together"):
        type(network).model_validate(
            {**network.model_dump(), "expected_oscillator_input_function": "XTAL_IN"}
        )
