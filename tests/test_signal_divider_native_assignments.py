"""Mapped divider calculations require reliable native pin assignments."""

import pytest

from kicad_tooling.hwrepo.signal_dividers import scan_signal_divider_map
from tests.design_lint_fixtures.signal_divider import signal_divider_map, signal_divider_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.design_lint_rule(rule_id="interface.signal_divider_input_range_mismatch"),
]


@pytest.mark.parametrize("pin", ("U1.2", "R1.1", "R1.2", "R2.1", "R2.2"))
@pytest.mark.parametrize("fault", ("duplicate", "no_connect", "inventory"))
def test_ambiguous_pin_cannot_establish_divider_calculation(pin: str, fault: str) -> None:
    observed = signal_divider_netlist()
    nets = dict(observed.nets)
    net = next(name for name, pins in nets.items() if pin in pins)
    if fault == "duplicate":
        nets[net] += (pin,)
        observed = observed.model_copy(update={"nets": nets})
    elif fault == "no_connect":
        observed = observed.model_copy(
            update={"pin_electrical_types": {**observed.pin_electrical_types, pin: "no_connect"}}
        )
    else:
        reference = pin.split(".")[0]
        observed = observed.model_copy(
            update={
                "component_pin_numbers": {**observed.component_pin_numbers, reference: ("1", "1")}
            }
        )
    entry = scan_signal_divider_map(signal_divider_map(), observed, "a" * 64).entries[0]
    assert entry.status == "INCOMPLETE"
    assert entry.calculated_input_minimum_v is None
    assert any(
        f"{pin} native assignment is ambiguous or unverified" in issue for issue in entry.issues
    )


def test_reliable_divider_assignments_remain_complete() -> None:
    entry = scan_signal_divider_map(
        signal_divider_map(), signal_divider_netlist(), "a" * 64
    ).entries[0]
    assert entry.status == "COMPLETE"
    assert entry.calculated_input_minimum_v is not None
