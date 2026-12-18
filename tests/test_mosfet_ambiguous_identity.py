"""Ambiguous native identity must never authorize MOSFET stress checks."""

import pytest

from kicad_tooling.hwrepo.mosfet_stress import mosfet_stress_checks
from tests.test_mosfet_stress import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint]


@pytest.mark.parametrize("field", ["components", "component_symbols", "component_pin_numbers"])
@pytest.mark.parametrize("reverse", [False, True])
def test_duplicate_native_reference_spellings_fail_closed(field: str, reverse: bool) -> None:
    observed = netlist()
    mapping = dict(getattr(observed, field))
    mapping["q1"] = mapping["Q1"]
    if reverse:
        mapping = dict(reversed(tuple(mapping.items())))
    observed = observed.model_copy(update={field: mapping})
    checks = {row.id: row for row in mosfet_stress_checks(requirement(), observed)}
    assert checks["mosfet-stress/switch-q1/identity"].status == "FAIL"
    assert checks["mosfet-stress/switch-q1/state-on/vds"].status == "NOT_APPLICABLE"


def test_duplicate_native_pin_numbers_fail_closed() -> None:
    observed = netlist().model_copy(update={"component_pin_numbers": {"Q1": ("1", "2", "3", "3")}})
    checks = {row.id: row for row in mosfet_stress_checks(requirement(), observed)}
    assert checks["mosfet-stress/switch-q1/identity"].status == "FAIL"
