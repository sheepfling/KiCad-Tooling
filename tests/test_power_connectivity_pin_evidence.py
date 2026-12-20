"""Direct power checks reject ambiguous native pin evidence."""

import pytest

from kicad_tooling.hwrepo.power_connectivity import power_connectivity_checks
from tests.electrical_power_connectivity_support import (
    power_connectivity_netlist,
    power_connectivity_requirement,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("fault", ["repeated", "spelling", "no-connect", "open", "net-name"])
def test_ambiguous_direct_power_pin_cannot_pass(fault: str) -> None:
    observed = power_connectivity_netlist()
    if fault == "repeated":
        update = {"nets": {**observed.nets, "VIN_IN": (*observed.nets["VIN_IN"], "U40.1")}}
    elif fault == "spelling":
        update = {"pin_functions": {"u40.1": "VIN"}}
    elif fault == "no-connect":
        update = {"pin_electrical_types": {"U40.1": "no_connect"}}
    elif fault == "net-name":
        update = {"nets": {**observed.nets, "vin_in": ("J99.1",)}}
    else:
        update = {"unconnected_nets": {"unconnected-U40": ("U40.1",)}}
    observed = observed.model_copy(update=update)
    rows = power_connectivity_checks(power_connectivity_requirement(), observed)
    assert next(row.status for row in rows if "/load/" in row.id) == "FAIL"


def test_unambiguous_power_pins_pass() -> None:
    rows = power_connectivity_checks(power_connectivity_requirement(), power_connectivity_netlist())
    assert all(row.status == "PASS" for row in rows)


@pytest.mark.parametrize("exact", (False, True))
def test_direct_power_requires_exact_native_terminal(exact: bool) -> None:
    observed = power_connectivity_netlist()
    observed = observed.model_copy(
        update={
            "component_pin_numbers": {**observed.component_pin_numbers, "U40": ("A",)},
            "nets": {
                net: tuple("U40.A" if pin == "U40.1" else pin for pin in pins)
                for net, pins in observed.nets.items()
            },
        }
    )
    spec = power_connectivity_requirement()
    rail = spec.rails[0]
    load = rail.loads[0]
    endpoint = load.endpoints[0].model_copy(update={"pins": ("U40.A" if exact else "U40.a",)})
    load = load.model_copy(update={"endpoints": (endpoint,)})
    rail = rail.model_copy(update={"loads": (load,)})
    rows = power_connectivity_checks(spec.model_copy(update={"rails": (rail,)}), observed)
    assert next(row.status for row in rows if "/load/" in row.id) == ("PASS" if exact else "FAIL")
