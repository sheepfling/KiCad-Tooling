"""Mapped charge and discharge paths preserve native terminal numbers."""

import pytest

from tests.test_capacitor_discharge_path import discharge_path_netlist
from tests.test_capacitor_rc_charge_path import charge_path_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("charge", (False, True))
def test_case_distinct_native_resistor_terminal_cannot_establish_path(charge: bool) -> None:
    source = charge_path_netlist() if charge else discharge_path_netlist()
    source = source.model_copy(
        update={
            "component_pin_numbers": {**source.component_pin_numbers, "R1": ("1A", "2")},
            "nets": {
                net: tuple("R1.1A" if pin == "R1.1" else pin for pin in pins)
                for net, pins in source.nets.items()
            },
        }
    )
    # An authored lower-case terminal is distinct from the observed upper-case one.
    if charge:
        from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
        from tests.test_capacitor_rc_charge import charge_envelope
        from tests.test_capacitor_rc_charge_path import charge_resistor
        from tests.test_component_voltage_ratings import requirement

        resistor = charge_resistor().model_copy(update={"pins": ("R1.1a", "R1.2")})
        spec = requirement()
        entry = spec.requirements[0].model_copy(
            update={"rc_charge": charge_envelope().model_copy(update={"resistor": resistor})}
        )
        rows = component_voltage_rating_checks(
            spec.model_copy(update={"requirements": (entry,)}), source
        )
    else:
        from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
        from tests.test_capacitor_discharge_path import discharge_resistor
        from tests.test_capacitor_discharge_time import discharge_envelope
        from tests.test_component_voltage_ratings import requirement

        resistor = discharge_resistor().model_copy(update={"pins": ("R1.1a", "R1.2")})
        spec = requirement()
        entry = spec.requirements[0].model_copy(
            update={
                "discharge_time": discharge_envelope().model_copy(update={"resistor": resistor})
            }
        )
        rows = component_voltage_rating_checks(
            spec.model_copy(update={"requirements": (entry,)}), source
        )
    suffix = "/rc-charge-path" if charge else "/discharge-path"
    assert next(row for row in rows if row.id.endswith(suffix)).status == "FAIL"
