"""Review omitted named supply pins on ICs with an authored decoupling map."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.ic_decoupling_models import IcDecouplingExclusion, IcDecouplingMap
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.ic_decoupling import ic_decoupling_map
from tests.design_lint_fixtures.ic_decoupling_coverage import ic_decoupling_supply_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]
RULE = "power.ic_decoupling_pin_unreviewed"


@pytest.mark.design_lint_rule(rule_id=RULE)
@pytest.mark.parametrize(
    "function, expected", (("VDDIO", True), ("VDD2", True), ("GND", False), ("EN", False))
)
def test_named_supply_pin_requires_review(function: str, expected: bool) -> None:
    report = evaluate(
        "synthetic",
        coach(ic_decoupling_supply_netlist(function)),
        DesignLintPolicy(ic_decoupling_map=ic_decoupling_map()),
    )
    findings = [item for item in report.findings if item.rule_id == RULE]
    assert len(findings) == int(expected)
    if findings:
        assert findings[0].mode == "review"
        assert findings[0].evidence["power_pin"] == ("U1.2",)


@pytest.mark.design_lint_rule(rule_id=RULE)
def test_reviewed_exclusion_and_unconfigured_map_are_quiet() -> None:
    observed = ic_decoupling_supply_netlist()
    mapping = ic_decoupling_map().model_copy(
        update={
            "excluded_pins": (
                IcDecouplingExclusion(
                    pin="U1.2", expected_function="VDDIO", basis="Synthetic internal supply bypass"
                ),
            )
        }
    )
    for policy in (DesignLintPolicy(), DesignLintPolicy(ic_decoupling_map=mapping)):
        report = evaluate("synthetic", coach(observed), policy)
        assert not any(item.rule_id == RULE for item in report.findings)


@pytest.mark.design_lint_rule(rule_id=RULE)
@pytest.mark.parametrize("pin", ("U1.1", "U2.2", "U1"))
def test_exclusions_reject_mapped_or_unrelated_pins(pin: str) -> None:
    with pytest.raises(ValidationError):
        IcDecouplingMap(
            requirements=ic_decoupling_map().requirements,
            excluded_pins=(
                IcDecouplingExclusion(pin=pin, expected_function="VDDIO", basis="Synthetic review"),
            ),
        )


@pytest.mark.design_lint_rule(rule_id=RULE)
def test_exclusion_does_not_hide_changed_native_function() -> None:
    mapping = ic_decoupling_map().model_copy(
        update={
            "excluded_pins": (
                IcDecouplingExclusion(
                    pin="U1.2", expected_function="VDDIO", basis="Synthetic review"
                ),
            )
        }
    )
    report = evaluate(
        "synthetic",
        coach(ic_decoupling_supply_netlist("VDD2")),
        DesignLintPolicy(ic_decoupling_map=mapping),
    )
    assert any(item.rule_id == RULE for item in report.findings)
