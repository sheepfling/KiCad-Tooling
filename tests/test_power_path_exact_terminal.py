"""Mapped power paths preserve exact native terminal numbers."""

import pytest

from kicad_tooling.hwrepo.power_paths import power_path_endpoint_issues
from tests.design_lint_fixtures.power_paths import power_path_map
from tests.test_power_paths import power_path_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


def test_endpoint_case_distinct_terminal_cannot_match() -> None:
    endpoint = power_path_map().paths[0].start
    observed = power_path_netlist()
    assert not power_path_endpoint_issues(endpoint, observed)
    reference = endpoint.reference
    pin = endpoint.pin
    number = pin.rsplit(".", 1)[1]
    observed = observed.model_copy(
        update={
            "component_pin_numbers": {
                **observed.component_pin_numbers,
                reference: tuple(
                    n + "A" if n == number else n for n in observed.component_pin_numbers[reference]
                ),
            },
            "nets": {
                net: tuple(pin + "A" if item == pin else item for item in pins)
                for net, pins in observed.nets.items()
            },
        }
    )
    endpoint = endpoint.model_copy(update={"pin": pin + "a"})
    assert power_path_endpoint_issues(endpoint, observed)
