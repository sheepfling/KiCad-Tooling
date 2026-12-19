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


@pytest.mark.design_lint_rule(rule_id=RULE)
@pytest.mark.parametrize("changed", (False, True))
def test_pin_exclusion_reopens_after_ic_substitution(changed: bool) -> None:
    observed = ic_decoupling_supply_netlist()
    if changed:
        symbols = dict(observed.component_symbols)
        symbols["U1"] = "Synthetic:Replacement"
        observed = observed.model_copy(update={"component_symbols": symbols})
    mapping = ic_decoupling_map().model_copy(
        update={
            "excluded_pins": (
                IcDecouplingExclusion(
                    pin="U1.2", expected_function="VDDIO", basis="Synthetic reviewed device"
                ),
            )
        }
    )
    report = evaluate("synthetic", coach(observed), DesignLintPolicy(ic_decoupling_map=mapping))
    findings = [item for item in report.findings if item.rule_id == RULE]
    assert len(findings) == int(changed)
    if findings:
        assert "changed IC identity" in findings[0].evidence["coverage_reason"][0]


@pytest.mark.design_lint_rule(rule_id=RULE)
@pytest.mark.parametrize("missing", ("function", "type"))
def test_missing_supply_metadata_requests_review(missing: str) -> None:
    observed = ic_decoupling_supply_netlist()
    functions = dict(observed.pin_functions)
    kinds = dict(observed.pin_electrical_types)
    if missing == "function":
        functions.pop("U1.2")
    else:
        kinds.pop("U1.2")
    observed = observed.model_copy(
        update={"pin_functions": functions, "pin_electrical_types": kinds}
    )
    report = evaluate(
        "synthetic", coach(observed), DesignLintPolicy(ic_decoupling_map=ic_decoupling_map())
    )
    finding = next(item for item in report.findings if item.rule_id == RULE)
    assert finding.evidence["power_pin"] == ("U1.2",)
    assert "native" in finding.evidence["coverage_reason"][0].casefold()


@pytest.mark.design_lint_rule(rule_id=RULE)
@pytest.mark.parametrize("inventory", ((), ("1", "1"), ("1", "2")))
def test_missing_or_ambiguous_inventory_requests_review(inventory: tuple[str, ...]) -> None:
    observed = ic_decoupling_supply_netlist().model_copy(
        update={
            "component_pin_numbers": {"U1": inventory}
            if not inventory
            else {"U1": inventory}
            if inventory == ("1", "1")
            else {"U1": inventory, "u1": ("1", "2")}
        }
    )
    report = evaluate(
        "synthetic", coach(observed), DesignLintPolicy(ic_decoupling_map=ic_decoupling_map())
    )
    findings = [item for item in report.findings if item.rule_id == RULE]
    assert len(findings) == 1
    assert "inventory" in findings[0].evidence["coverage_reason"][0]


@pytest.mark.design_lint_rule(rule_id=RULE)
@pytest.mark.parametrize("complete", (False, True))
def test_pin_coverage_requires_complete_native_inventory(complete: bool) -> None:
    observed = ic_decoupling_supply_netlist("EN").model_copy(
        update={"complete_symbol_inventories": ("U1",) if complete else ()}
    )
    report = evaluate(
        "synthetic", coach(observed), DesignLintPolicy(ic_decoupling_map=ic_decoupling_map())
    )
    findings = [item for item in report.findings if item.rule_id == RULE]
    assert len(findings) == int(not complete)
    if findings:
        assert "inventory" in findings[0].evidence["coverage_reason"][0]


@pytest.mark.design_lint_rule(rule_id=RULE)
@pytest.mark.parametrize("kind", ("power_in", "passive"))
def test_named_supply_with_conflicting_type_is_reviewed(kind: str) -> None:
    observed = ic_decoupling_supply_netlist("VDD2")
    observed = observed.model_copy(
        update={"pin_electrical_types": {**observed.pin_electrical_types, "U1.2": kind}}
    )
    report = evaluate(
        "synthetic", coach(observed), DesignLintPolicy(ic_decoupling_map=ic_decoupling_map())
    )
    finding = next(item for item in report.findings if item.rule_id == RULE)
    assert ("conflicts" in finding.evidence["coverage_reason"][0]) == (kind == "passive")


@pytest.mark.design_lint_rule(rule_id=RULE)
def test_mapped_supply_absent_from_complete_inventory_is_reviewed() -> None:
    observed = ic_decoupling_supply_netlist("EN")
    observed = observed.model_copy(
        update={"component_pin_numbers": {**observed.component_pin_numbers, "U1": ("2",)}}
    )
    report = evaluate(
        "synthetic", coach(observed), DesignLintPolicy(ic_decoupling_map=ic_decoupling_map())
    )
    finding = next(item for item in report.findings if item.rule_id == RULE)
    assert finding.evidence["power_pin"] == ("U1.1",)
    assert "absent" in finding.evidence["coverage_reason"][0]


@pytest.mark.design_lint_rule(rule_id=RULE)
def test_unknown_pin_role_and_type_cannot_establish_coverage() -> None:
    observed = ic_decoupling_supply_netlist("EN")
    observed = observed.model_copy(
        update={
            "pin_functions": {k: v for k, v in observed.pin_functions.items() if k != "U1.2"},
            "pin_electrical_types": {
                k: v for k, v in observed.pin_electrical_types.items() if k != "U1.2"
            },
        }
    )
    report = evaluate(
        "synthetic", coach(observed), DesignLintPolicy(ic_decoupling_map=ic_decoupling_map())
    )
    finding = next(item for item in report.findings if item.rule_id == RULE)
    assert finding.evidence["power_pin"] == ("U1.2",)
    assert "role" in finding.evidence["coverage_reason"][0]
