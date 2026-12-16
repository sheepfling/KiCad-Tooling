"""Check authored RC capacitor terminal functions when polarity matters."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import ContractCoachReport, DesignLintPolicy
from tests.test_rc_filters import rc_filter_map, rc_filter_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="filter.rc_corner_mismatch"),
]


@pytest.mark.parametrize(
    ("functions", "expected"),
    (
        ({"C1.1": "+", "C1.2": "-"}, "COMPLETE"),
        ({"C1.1": "-", "C1.2": "+"}, "INCOMPLETE"),
        ({"C1.1": "+"}, "INCOMPLETE"),
    ),
)
def test_capacitor_terminal_functions_bind_native_evidence(functions, expected) -> None:
    mapping = rc_filter_map()
    (item,) = mapping.filters
    item = item.model_copy(
        update={
            "expected_capacitor_signal_function": "+",
            "expected_capacitor_reference_function": "-",
        }
    )
    observed = rc_filter_netlist().model_copy(update={"pin_functions": functions})
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-rc",
        observed=observed,
        netlist_sha256="a" * 64,
    )
    report = evaluate(
        "synthetic-rc",
        coach,
        DesignLintPolicy(rc_filter_map=mapping.model_copy(update={"filters": (item,)})),
    )
    (entry,) = report.rc_filter_coverage.entries
    assert entry.status == expected
    assert entry.capacitor_signal_function == functions.get("C1.1")
    assert entry.capacitor_reference_function == functions.get("C1.2")
    if expected == "INCOMPLETE":
        assert any("function" in issue for issue in entry.issues)


def test_capacitor_functions_require_both_terminals() -> None:
    item = rc_filter_map().filters[0]
    with pytest.raises(ValidationError, match="functions must be supplied together"):
        type(item).model_validate({**item.model_dump(), "expected_capacitor_signal_function": "+"})


def test_reversed_capacitor_connections_are_incomplete() -> None:
    mapping = rc_filter_map()
    (item,) = mapping.filters
    item = item.model_copy(
        update={
            "expected_capacitor_signal_function": "+",
            "expected_capacitor_reference_function": "-",
        }
    )
    observed = rc_filter_netlist().model_copy(
        update={
            "pin_functions": {"C1.1": "+", "C1.2": "-"},
            "nets": {"FILTER_IN": ("R1.1",), "FILTER_OUT": ("R1.2", "C1.2"), "GND": ("C1.1",)},
        }
    )
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-rc",
        observed=observed,
        netlist_sha256="a" * 64,
    )
    report = evaluate(
        "synthetic-rc",
        coach,
        DesignLintPolicy(rc_filter_map=mapping.model_copy(update={"filters": (item,)})),
    )
    (entry,) = report.rc_filter_coverage.entries
    assert entry.status == "INCOMPLETE"
    assert any("C1.1 must connect to FILTER_OUT" in issue for issue in entry.issues)
