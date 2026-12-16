"""Opt-in recognition of direct low-resistance power-path bypasses."""

import pytest

from kicad_tooling.hwrepo.power_path_models import power_path_map_sha256
from kicad_tooling.hwrepo.power_paths import power_path_mismatches
from tests.design_lint_fixtures.power_paths import power_path_map, power_path_netlist
from tests.test_power_path_forbidden_bypass import bypass_map, bypass_netlist

RULE_ID = "power.mapped_series_path_mismatch"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def resistive_map():
    path_map = power_path_map()
    path = path_map.paths[0].model_copy(update={"review_low_resistance_bypass": True})
    return path_map.model_copy(update={"paths": (path,)})


def resistive_netlist(*, value="0R", bypass=True, dnp=False):
    observed = bypass_netlist(bypass=bypass, dnp=dnp)
    resistor = observed.components["R9"].model_copy(update={"value": value})
    return observed.model_copy(
        update={
            "components": {**observed.components, "R9": resistor},
            "component_symbols": {**observed.component_symbols, "R9": "Device:R"},
        }
    )


@pytest.mark.parametrize(
    ("value", "bypass", "dnp", "expected"),
    (
        pytest.param("0R", True, False, True, id="zero-ohm"),
        pytest.param("0R5", True, False, True, id="half-ohm"),
        pytest.param("1", True, False, True, id="threshold"),
        pytest.param("1k", True, False, False, id="higher-resistance"),
        pytest.param("unknown", True, False, False, id="unparsed-value"),
        pytest.param("0R", False, False, False, id="other-net"),
        pytest.param("0R", True, True, False, id="dnp"),
    ),
)
def test_low_resistance_bypass_requires_opt_in(value, bypass, dnp, expected):
    observed = resistive_netlist(value=value, bypass=bypass, dnp=dnp)
    assert not power_path_mismatches(power_path_map(), observed)
    mismatches = power_path_mismatches(resistive_map(), observed)
    assert bool(mismatches) == expected
    if expected:
        assert "R9" in mismatches[0].issues[0]
        assert "review possible series-path bypass" in mismatches[0].issues[0]


def test_explicit_forbidden_reference_is_not_reported_twice():
    path_map = bypass_map()
    path = path_map.paths[0].model_copy(update={"review_low_resistance_bypass": True})
    path_map = path_map.model_copy(update={"paths": (path,)})
    (mismatch,) = power_path_mismatches(path_map, resistive_netlist())
    assert len(mismatch.issues) == 1
    assert "R9 bridges" in mismatch.issues[0]


def test_opt_in_changes_digest():
    assert power_path_map_sha256(resistive_map()) != power_path_map_sha256(power_path_map())


@pytest.mark.parametrize("span", ("VIN", "VPROTECTED", "VLOAD"))
def test_multistage_bypass_checks_each_element_and_full_path(span):
    path_map = power_path_map(two_elements=True)
    path = path_map.paths[0].model_copy(update={"review_low_resistance_bypass": True})
    path_map = path_map.model_copy(update={"paths": (path,)})
    observed = power_path_netlist(two_elements=True)
    bridge = resistive_netlist()
    nets = dict(observed.nets)
    first, second = {
        "VIN": ("VIN", "VPROTECTED"),
        "VPROTECTED": ("VPROTECTED", "VLOAD"),
        "VLOAD": ("VIN", "VLOAD"),
    }[span]
    nets[first] = (*nets[first], "R9.1")
    nets[second] = (*nets[second], "R9.2")
    observed = observed.model_copy(
        update={
            "components": {**observed.components, "R9": bridge.components["R9"]},
            "component_symbols": {**observed.component_symbols, "R9": "Device:R"},
            "component_pin_numbers": {**observed.component_pin_numbers, "R9": ("1", "2")},
            "nets": nets,
        }
    )
    (mismatch,) = power_path_mismatches(path_map, observed)
    assert len(mismatch.issues) == 1
    assert "R9 is a 0 ohm resistor" in mismatch.issues[0]
