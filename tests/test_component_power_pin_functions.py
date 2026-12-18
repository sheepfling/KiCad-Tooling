"""Power checks require reviewed native terminal functions when specified."""

import pytest

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from tests.test_component_power_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("functions,expected", ((("A", "B"), "PASS"), (("B", "A"), "FAIL")))
def test_power_rating_terminal_functions(functions: tuple[str, str], expected: str) -> None:
    spec = requirement()
    entry = spec.requirements[0].model_copy(update={"expected_pin_functions": ("A", "B")})
    observed = netlist().model_copy(
        update={"pin_functions": dict(zip(("R1.1", "R1.2"), functions, strict=True))}
    )
    checks = component_power_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), observed
    )
    assert next(c for c in checks if c.id.endswith("/pin-1-function")).status == expected
    assert next(c for c in checks if c.id.endswith("/utilization")).status == (
        "PASS" if expected == "PASS" else "NOT_APPLICABLE"
    )


@pytest.mark.parametrize("kind,expected", (("passive", "PASS"), ("output", "FAIL")))
def test_power_rating_terminal_type(kind: str, expected: str) -> None:
    spec = requirement()
    entry = spec.requirements[0].model_copy(
        update={"expected_pin_electrical_types": ("passive", "passive")}
    )
    observed = netlist().model_copy(
        update={"pin_electrical_types": {"R1.1": kind, "R1.2": "passive"}}
    )
    checks = component_power_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), observed
    )
    assert next(c for c in checks if c.id.endswith("/pin-1-electrical-type")).status == expected
    assert next(c for c in checks if c.id.endswith("/utilization")).status == (
        "PASS" if expected == "PASS" else "NOT_APPLICABLE"
    )
