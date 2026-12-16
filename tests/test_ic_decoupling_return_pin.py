"""Reviewed IC return pins must remain on the declared return net."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.ic_decoupling_models import IcDecouplingRequirement
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.ic_decoupling import ic_decoupling_map, ic_decoupling_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id="power.ic_decoupling_below_project_minimum"),
]
RULE = "power.ic_decoupling_below_project_minimum"


@pytest.mark.parametrize("return_net,valid", (("GND", True), ("GND_ISO", False)))
def test_reviewed_ic_return_assignment(return_net: str, valid: bool) -> None:
    mapping = ic_decoupling_map()
    requirement = mapping.requirements[0].model_copy(update={"return_pin": "U1.2"})
    mapping = mapping.model_copy(update={"requirements": (requirement,)})
    observed = ic_decoupling_netlist(("100nF",), return_net=return_net)
    report = evaluate("synthetic", coach(observed), DesignLintPolicy(ic_decoupling_map=mapping))
    findings = [item for item in report.findings if item.rule_id == RULE]
    assert len(findings) == int(not valid)
    if findings:
        assert "U1.2" in findings[0].message


@pytest.mark.parametrize("pin", ("U1.3", "U1.2"))
def test_missing_return_inventory_or_assignment_requests_review(pin: str) -> None:
    mapping = ic_decoupling_map()
    requirement = mapping.requirements[0].model_copy(update={"return_pin": pin})
    observed = ic_decoupling_netlist(("100nF",))
    observed = observed.model_copy(update={"nets": {"+3V3": observed.nets["+3V3"]}})
    report = evaluate(
        "synthetic",
        coach(observed),
        DesignLintPolicy(
            ic_decoupling_map=mapping.model_copy(update={"requirements": (requirement,)})
        ),
    )
    assert any(item.rule_id == RULE and pin in item.message for item in report.findings)


@pytest.mark.parametrize("pin", ("U2.2", "U1.1", "U1"))
def test_return_pin_must_belong_to_ic_and_differ_from_supply(pin: str) -> None:
    data = ic_decoupling_map().requirements[0].model_dump()
    with pytest.raises(ValidationError):
        IcDecouplingRequirement.model_validate({**data, "return_pin": pin})


@pytest.mark.parametrize("function,valid", (("GND", True), ("AGND", False), (None, False)))
def test_reviewed_return_function(function: str | None, valid: bool) -> None:
    mapping = ic_decoupling_map()
    requirement = mapping.requirements[0].model_copy(
        update={"return_pin": "U1.2", "expected_return_function": "GND"}
    )
    observed = ic_decoupling_netlist(("100nF",))
    functions = dict(observed.pin_functions)
    if function is None:
        functions.pop("U1.2")
    else:
        functions["U1.2"] = function
    observed = observed.model_copy(update={"pin_functions": functions})
    report = evaluate(
        "synthetic",
        coach(observed),
        DesignLintPolicy(
            ic_decoupling_map=mapping.model_copy(update={"requirements": (requirement,)})
        ),
    )
    findings = [item for item in report.findings if item.rule_id == RULE]
    assert len(findings) == int(not valid)
    if findings:
        assert "U1.2 function" in findings[0].message


def test_return_function_requires_pin() -> None:
    data = ic_decoupling_map().requirements[0].model_dump()
    with pytest.raises(ValidationError, match="requires a return pin"):
        IcDecouplingRequirement.model_validate({**data, "expected_return_function": "GND"})


@pytest.mark.parametrize("kind,valid", (("passive", True), ("input", False), (None, False)))
def test_reviewed_return_electrical_type(kind: str | None, valid: bool) -> None:
    mapping = ic_decoupling_map()
    requirement = mapping.requirements[0].model_copy(
        update={"return_pin": "U1.2", "expected_return_type": "passive"}
    )
    observed = ic_decoupling_netlist(("100nF",))
    types = dict(observed.pin_electrical_types)
    if kind is None:
        types.pop("U1.2")
    else:
        types["U1.2"] = kind
    observed = observed.model_copy(update={"pin_electrical_types": types})
    report = evaluate(
        "synthetic",
        coach(observed),
        DesignLintPolicy(
            ic_decoupling_map=mapping.model_copy(update={"requirements": (requirement,)})
        ),
    )
    findings = [item for item in report.findings if item.rule_id == RULE]
    assert len(findings) == int(not valid)
    if findings:
        assert "U1.2 electrical type" in findings[0].message


def test_return_type_requires_pin() -> None:
    data = ic_decoupling_map().requirements[0].model_dump()
    with pytest.raises(ValidationError, match="requires a return pin"):
        IcDecouplingRequirement.model_validate({**data, "expected_return_type": "passive"})
