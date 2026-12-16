"""Unknown fitted resistor values must not disappear from feedback topology."""

import pytest

from kicad_tooling.hwrepo.models import ComponentContract
from kicad_tooling.hwrepo.regulator_feedback import scan_regulator_feedback_map
from tests.test_regulator_feedback import regulator_feedback_map, regulator_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id="power.regulator_feedback_mismatch"),
]


@pytest.mark.parametrize("case", ("unknown", "dnp", "unrelated", "zero"))
def test_feedback_unknown_resistor_is_not_silently_omitted(case: str) -> None:
    observed = regulator_netlist()
    nets = dict(observed.nets)
    nets["FB" if case != "unrelated" else "AUX"] = (
        *nets.get("FB" if case != "unrelated" else "AUX", ()),
        "R3.1",
    )
    nets["GND"] = (*nets["GND"], "R3.2")
    observed = observed.model_copy(
        update={
            "nets": nets,
            "components": {
                **observed.components,
                "R3": ComponentContract(
                    value="0R" if case == "zero" else "unknown", footprint="Synthetic:0603"
                ),
            },
            "component_symbols": {**observed.component_symbols, "R3": "Device:R"},
            "component_pin_numbers": {**observed.component_pin_numbers, "R3": ("1", "2")},
            "dnp_components": ("R3",) if case == "dnp" else (),
        }
    )
    (entry,) = scan_regulator_feedback_map(regulator_feedback_map(), observed, "a" * 64).entries
    assert entry.status == ("INCOMPLETE" if case in ("unknown", "zero") else "COMPLETE")
    if case == "unknown":
        assert any("unsupported values" in issue and "R3" in issue for issue in entry.issues)
