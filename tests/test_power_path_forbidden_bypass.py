"""Explicitly forbidden parallel bridges on mapped power paths."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.models import ComponentContract
from kicad_tooling.hwrepo.power_path_models import PowerPathMap, power_path_map_sha256
from kicad_tooling.hwrepo.power_paths import power_path_mismatches
from tests.design_lint_fixtures.power_paths import power_path_map, power_path_netlist

RULE_ID = "power.mapped_series_path_mismatch"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def bypass_map():
    path_map = power_path_map()
    path = path_map.paths[0].model_copy(update={"forbidden_bypass_references": ("R9",)})
    return path_map.model_copy(update={"paths": (path,)})


def bypass_netlist(*, bypass: bool = True, dnp: bool = False, missing: bool = False):
    observed = power_path_netlist()
    nets = dict(observed.nets)
    nets["VIN"] = (*nets["VIN"], "R9.1")
    nets["VLOAD" if bypass else "OTHER"] = (*nets.get("VLOAD" if bypass else "OTHER", ()), "R9.2")
    if missing:
        nets = {net: tuple(pin for pin in pins if pin != "R9.2") for net, pins in nets.items()}
    return observed.model_copy(
        update={
            "components": {
                **observed.components,
                "R9": ComponentContract(value="0R", footprint="Synthetic:0603"),
            },
            "component_symbols": {**observed.component_symbols, "R9": "Device:R"},
            "component_pin_numbers": {**observed.component_pin_numbers, "R9": ("1", "2")},
            "nets": nets,
            "dnp_components": ("R9",) if dnp else (),
        }
    )


@pytest.mark.parametrize(
    ("bypass", "dnp", "missing", "issue"),
    (
        pytest.param(True, False, False, "R9 bridges VIN and VLOAD", id="fitted-bypass"),
        pytest.param(False, False, False, None, id="other-net"),
        pytest.param(True, True, False, None, id="dnp-bypass"),
        pytest.param(True, False, True, "assignments are incomplete", id="missing-pin"),
    ),
)
def test_only_authored_forbidden_bridges_are_reported(
    bypass: bool, dnp: bool, missing: bool, issue: str | None
) -> None:
    observed = bypass_netlist(bypass=bypass, dnp=dnp, missing=missing)
    assert not power_path_mismatches(power_path_map(), observed)
    mismatches = power_path_mismatches(bypass_map(), observed)
    if issue is None:
        assert not mismatches
    else:
        assert len(mismatches) == 1
        assert any(issue in item for item in mismatches[0].issues)


def test_bypass_reference_must_be_unique_and_outside_path():
    raw = power_path_map().model_dump(mode="json")
    raw["paths"] = tuple(raw["paths"])
    raw["paths"][0]["elements"] = tuple(raw["paths"][0]["elements"])
    raw["paths"][0]["forbidden_bypass_references"] = ("FB1",)
    with pytest.raises(ValidationError, match="outside the path"):
        PowerPathMap.model_validate(raw)


def test_bypass_map_changes_digest():
    assert power_path_map_sha256(bypass_map()) != power_path_map_sha256(power_path_map())


def test_ambiguous_reference_is_reported():
    observed = bypass_netlist()
    observed = observed.model_copy(
        update={"components": {**observed.components, "r9": observed.components["R9"]}}
    )
    (mismatch,) = power_path_mismatches(bypass_map(), observed)
    assert "R9 bypass component identity is ambiguous" in mismatch.issues


@pytest.mark.parametrize("exact", (False, True))
def test_forbidden_bridge_requires_exact_native_pin_number(exact: bool) -> None:
    observed = bypass_netlist()
    observed = observed.model_copy(
        update={
            "component_pin_numbers": {**observed.component_pin_numbers, "R9": ("A", "B")},
            "nets": {
                net: tuple(
                    {"R9.1": "r9.A", "R9.2": "R9.B" if exact else "R9.b"}.get(pin, pin)
                    for pin in pins
                )
                for net, pins in observed.nets.items()
            },
        }
    )
    (mismatch,) = power_path_mismatches(bypass_map(), observed)
    assert any("R9 bridges" in issue for issue in mismatch.issues) is exact
    if not exact:
        assert any("R9 bypass pin assignments are incomplete" in issue for issue in mismatch.issues)


@pytest.mark.parametrize(
    ("first", "second"),
    (("VIN", "VPROTECTED"), ("VPROTECTED", "VLOAD"), ("VIN", "VLOAD")),
)
def test_forbidden_reference_covers_each_mapped_stage(first: str, second: str) -> None:
    path_map = power_path_map(two_elements=True)
    path = path_map.paths[0].model_copy(update={"forbidden_bypass_references": ("R9",)})
    path_map = path_map.model_copy(update={"paths": (path,)})
    observed = power_path_netlist(two_elements=True)
    bridge = bypass_netlist()
    nets = dict(observed.nets)
    nets[first] = (*nets[first], "R9.1")
    nets[second] = (*nets[second], "R9.2")
    observed = observed.model_copy(
        update={
            "components": {**observed.components, "R9": bridge.components["R9"]},
            "component_pin_numbers": {**observed.component_pin_numbers, "R9": ("1", "2")},
            "nets": nets,
        }
    )
    (mismatch,) = power_path_mismatches(path_map, observed)
    assert mismatch.issues == (
        f"R9 bridges {first} and {second}; the mapped series path is bypassed",
    )


def test_named_bridge_across_nonadjacent_partial_span():
    from kicad_tooling.hwrepo.power_path_topology import mapped_power_spans

    path = power_path_map(two_elements=True).paths[0]
    second = path.elements[1].model_copy(update={"side_b_net": "VSWITCH"})
    third = second.model_copy(
        update={
            "reference": "F2",
            "side_a_pin": "F2.1",
            "side_b_pin": "F2.2",
            "side_a_net": "VSWITCH",
            "side_b_net": "VLOAD",
        }
    )
    path = path.model_copy(update={"elements": (path.elements[0], second, third)})
    assert ("VIN", "VSWITCH") in mapped_power_spans(path)
    assert ("VPROTECTED", "VLOAD") in mapped_power_spans(path)
    assert len(mapped_power_spans(path)) == 6


@pytest.mark.parametrize("fault", ("no-connect", "open", "duplicate-inventory"))
def test_inconsistent_forbidden_bridge_requires_review(fault: str) -> None:
    observed = bypass_netlist()
    if fault == "no-connect":
        observed = observed.model_copy(update={"pin_electrical_types": {"R9.1": "no_connect"}})
    elif fault == "open":
        observed = observed.model_copy(update={"unconnected_nets": {"open": ("R9.1",)}})
    else:
        observed = observed.model_copy(
            update={
                "component_pin_numbers": {**observed.component_pin_numbers, "R9": ("1", "2", "2")}
            }
        )
    (mismatch,) = power_path_mismatches(bypass_map(), observed)
    assert any("R9 bypass" in issue for issue in mismatch.issues)
    assert not any("R9 bridges" in issue for issue in mismatch.issues)


@pytest.mark.parametrize("reference", ("FB1",))
def test_duplicate_mapped_element_inventory_requires_review(reference: str) -> None:
    observed = power_path_netlist()
    observed = observed.model_copy(
        update={"component_pin_numbers": {**observed.component_pin_numbers, reference: ("1", "1")}}
    )
    (mismatch,) = power_path_mismatches(power_path_map(), observed)
    assert any("duplicate numbers" in issue for issue in mismatch.issues)
