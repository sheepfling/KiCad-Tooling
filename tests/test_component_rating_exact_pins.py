"""Component rating evidence preserves native terminal spelling."""

from collections.abc import Callable
from typing import Any

import pytest

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_component_power_ratings import netlist as power_netlist
from tests.test_component_power_ratings import requirement as power_requirement
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def altered_evidence(spec: Any, source: Any) -> tuple[Any, Any]:
    item = spec.requirements[0]
    ref = item.reference
    old = item.pins[0].rsplit(".", 1)[1]
    altered = old + "A"
    wanted = old + "a"
    item = item.model_copy(update={"pins": (f"{ref}.{wanted}", item.pins[1])})
    spec = spec.model_copy(update={"requirements": (item,)})
    source = source.model_copy(
        update={
            "component_pin_numbers": {ref: (altered, item.pins[1].rsplit(".", 1)[1])},
            "nets": {
                net: tuple(f"{ref}.{altered}" if pin == f"{ref}.{old}" else pin for pin in pins)
                for net, pins in source.nets.items()
            },
        }
    )
    return spec, source


@pytest.mark.parametrize("kind", ("voltage", "power"))
def test_case_distinct_terminal_cannot_satisfy_rating(kind: str) -> None:
    check: Callable[..., Any]
    if kind == "voltage":
        spec, source = altered_evidence(requirement(), netlist())
        check = component_voltage_rating_checks
    else:
        spec, source = altered_evidence(power_requirement(), power_netlist())
        check = component_power_rating_checks
    rows = check(spec, source)
    assert next(row for row in rows if row.id.endswith("/pin-1")).status == "FAIL"
    assert next(row for row in rows if row.id.endswith("/utilization")).status == "NOT_APPLICABLE"
