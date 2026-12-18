"""Return-label review handles long and zero-padded ASCII indices."""

import pytest

from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.return_nets import return_net_groups

pytestmark = [pytest.mark.design_lint, pytest.mark.return_path_lint]


def test_long_numeric_suffixes_are_grouped_without_integer_conversion() -> None:
    first = "PWM_GND_" + "9" * 5000
    second = "PWM_GND_" + "8" * 5000
    observed = NetlistContract(components={}, nets={first: ("J1.1",), second: ("J2.1",)})
    (group,) = return_net_groups(observed)
    assert set(group.nets) == {first, second}


def test_zero_padding_does_not_create_distinct_indices() -> None:
    observed = NetlistContract(components={}, nets={"GND_01": ("J1.1",), "GND_1": ("J2.1",)})
    assert not return_net_groups(observed)
