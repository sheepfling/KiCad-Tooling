"""Reviewed symbol pin-function identity controls."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)
from kicad_tooling.hwrepo.pin_relationship_checks import pin_relationship_checks

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize(("function", "status"), (("GND", "PASS"), ("VCC", "FAIL"), (None, "FAIL")))
def test_reviewed_function_identity(function: str | None, status: str) -> None:
    observed = NetlistContract(
        components={"J1": ComponentContract(value="Synthetic", footprint="")},
        component_symbols={"J1": "Synthetic:Port"},
        component_pin_numbers={"J1": ("1",)},
        pin_functions={"J1.1": function} if function else {},
        nets={"RETURN": ("J1.1",)},
    )
    rule = PinRelationshipRule(
        id="return",
        basis="Synthetic pinout",
        topology="assigned",
        pins=("J1.1",),
        expected_pin_functions={"J1.1": "GND"},
    )
    (check,) = pin_relationship_checks(
        PinConnectivityAnalysis(basis="Synthetic", rules=(rule,)), observed
    )
    assert check.status == status
    if status == "FAIL":
        assert "pin function mismatches" in check.detail


@pytest.mark.parametrize("functions", ({"J2.1": "GND"}, {"J1.1": "GND", "j1.1": "GND"}))
def test_function_policy_requires_unique_rule_pins(functions: dict[str, str]) -> None:
    with pytest.raises(ValidationError):
        PinRelationshipRule(
            id="return",
            basis="Synthetic",
            topology="assigned",
            pins=("J1.1",),
            expected_pin_functions=functions,
        )


@pytest.mark.parametrize(
    ("kind", "status"),
    (("power_in", "PASS"), ("POWER_IN", "PASS"), ("output", "FAIL"), (None, "FAIL")),
)
def test_reviewed_electrical_type(kind: str | None, status: str) -> None:
    observed = NetlistContract(
        components={"J1": ComponentContract(value="Synthetic", footprint="")},
        pin_electrical_types={"J1.1": kind} if kind else {},
        nets={"SUPPLY": ("J1.1",)},
    )
    rule = PinRelationshipRule(
        id="supply",
        basis="Synthetic",
        topology="assigned",
        pins=("J1.1",),
        expected_pin_electrical_types={"J1.1": "power_in"},
    )
    (check,) = pin_relationship_checks(
        PinConnectivityAnalysis(basis="Synthetic", rules=(rule,)), observed
    )
    assert check.status == status
    if status == "FAIL":
        assert "pin electrical type mismatches" in check.detail


@pytest.mark.parametrize(
    "field,first,second",
    (
        ("expected_pin_functions", "GND", "VCC"),
        ("expected_pin_electrical_types", "power_in", "output"),
    ),
)
def test_conflicting_pin_metadata_contracts(field: str, first: str, second: str) -> None:
    rules = tuple(
        PinRelationshipRule.model_validate(
            {
                "id": name,
                "basis": "Synthetic",
                "topology": "assigned",
                "pins": ("J1.1",),
                field: {"J1.1": value},
            }
        )
        for name, value in (("first", first), ("second", second))
    )
    with pytest.raises(ValidationError, match="Conflicting expected"):
        PinConnectivityAnalysis(basis="Synthetic", rules=rules)


@pytest.mark.parametrize(
    ("symbol", "status"), (("Synthetic:Port", "PASS"), ("Other:Port", "FAIL"), (None, "FAIL"))
)
def test_reviewed_symbol_identity(symbol: str | None, status: str) -> None:
    observed = NetlistContract(
        components={"J1": ComponentContract(value="Synthetic", footprint="")},
        component_symbols={"J1": symbol} if symbol else {},
        nets={"RETURN": ("J1.1",)},
    )
    rule = PinRelationshipRule(
        id="return",
        basis="Synthetic",
        topology="assigned",
        pins=("J1.1",),
        expected_component_symbols={"J1": "Synthetic:Port"},
    )
    (check,) = pin_relationship_checks(
        PinConnectivityAnalysis(basis="Synthetic", rules=(rule,)), observed
    )
    assert check.status == status
    if status == "FAIL":
        assert "component symbol mismatches" in check.detail


def test_symbol_expectations_cannot_conflict_or_reference_unrelated_parts() -> None:
    first = PinRelationshipRule(
        id="first",
        basis="Synthetic",
        topology="assigned",
        pins=("J1.1",),
        expected_component_symbols={"J1": "Synthetic:Port"},
    )
    second = first.model_copy(
        update={"id": "second", "expected_component_symbols": {"J1": "Other:Port"}}
    )
    with pytest.raises(ValidationError, match="Conflicting expected symbol"):
        PinConnectivityAnalysis(basis="Synthetic", rules=(first, second))
    with pytest.raises(ValidationError, match="components in the rule"):
        PinRelationshipRule.model_validate(
            {**first.model_dump(), "expected_component_symbols": {"J2": "Synthetic:Port"}}
        )


@pytest.mark.parametrize(
    ("footprint", "status"), (("Synthetic:Header", "PASS"), ("Other:Header", "FAIL"), ("", "FAIL"))
)
def test_reviewed_footprint_identity(footprint: str, status: str) -> None:
    observed = NetlistContract(
        components={"J1": ComponentContract(value="Synthetic", footprint=footprint)},
        nets={"RETURN": ("J1.1",)},
    )
    rule = PinRelationshipRule(
        id="return",
        basis="Synthetic",
        topology="assigned",
        pins=("J1.1",),
        expected_component_footprints={"J1": "Synthetic:Header"},
    )
    (check,) = pin_relationship_checks(
        PinConnectivityAnalysis(basis="Synthetic", rules=(rule,)), observed
    )
    assert check.status == status
    if status == "FAIL":
        assert "component footprint mismatches" in check.detail


@pytest.mark.parametrize(
    ("part_id", "status"), (("PART-A", "PASS"), ("PART-B", "FAIL"), (None, "FAIL"))
)
def test_reviewed_part_identity(part_id: str | None, status: str) -> None:
    observed = NetlistContract(
        components={"J1": ComponentContract(value="Synthetic", footprint="", part_id=part_id)},
        nets={"RETURN": ("J1.1",)},
    )
    rule = PinRelationshipRule(
        id="return",
        basis="Synthetic",
        topology="assigned",
        pins=("J1.1",),
        expected_component_part_ids={"J1": "PART-A"},
    )
    (check,) = pin_relationship_checks(
        PinConnectivityAnalysis(basis="Synthetic", rules=(rule,)), observed
    )
    assert check.status == status
    if status == "FAIL":
        assert "component part ID mismatches" in check.detail
