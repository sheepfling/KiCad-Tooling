"""Hold-up calculations require matching optional native load evidence."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_charging_models import CapacitorHoldUpEnvelope
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from kicad_tooling.hwrepo.power_path_models import PowerPathEndpointRequirement
from tests.test_capacitor_discharge_injection_source import source_observation
from tests.test_component_constant_power_hold_up import constant_power
from tests.test_component_hold_up import hold_up
from tests.test_component_voltage_ratings import requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def load_endpoint() -> PowerPathEndpointRequirement:
    return PowerPathEndpointRequirement(
        reference="J1",
        pin="J1.1",
        symbol="Connector_Generic:Conn_01x02",
        footprint="Synthetic:Connector",
        net="VINPUT",
    )


def return_endpoint() -> PowerPathEndpointRequirement:
    return load_endpoint().model_copy(update={"pin": "J1.2", "net": "GND"})


@pytest.mark.parametrize("fault", [False, True])
def test_hold_up_load_path_controls_duration(fault: bool) -> None:
    endpoint = load_endpoint()
    spec = requirement()
    entry = spec.requirements[0].model_copy(
        update={
            "hold_up_envelope": hold_up(0.02).model_copy(update={"load_endpoint": endpoint}),
            "constant_power_hold_up": constant_power(0.0072).model_copy(
                update={"load_endpoint": endpoint}
            ),
        }
    )
    observed = source_observation()
    if fault:
        observed = observed.model_copy(update={"dnp_components": ("J1",)})
    checks = component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), observed
    )
    for name in ("hold-up-load-path", "constant-power-load-path"):
        assert next(c for c in checks if c.id.endswith("/" + name)).status == (
            "FAIL" if fault else "PASS"
        )
    for name in ("hold-up-duration", "constant-power-hold-up"):
        assert next(c for c in checks if c.id.endswith("/" + name)).status == (
            "NOT_APPLICABLE" if fault else "PASS"
        )


def test_load_endpoint_requires_endpoint_role() -> None:
    endpoint = load_endpoint().model_dump()
    endpoint.update(
        {
            "role": "current_controlled_sink",
            "part_id": "PART",
            "pin_function": "OUT",
            "pin_electrical_type": "output",
        }
    )
    with pytest.raises(ValidationError, match="load must be an endpoint"):
        CapacitorHoldUpEnvelope.model_validate(
            {**hold_up(1).model_dump(), "load_endpoint": endpoint}
        )


def test_load_return_must_match_native_pin_and_distinct_net() -> None:
    load, return_pin = load_endpoint(), return_endpoint()
    envelope = hold_up(0.02).model_copy(
        update={"load_endpoint": load, "return_endpoint": return_pin}
    )
    spec = requirement()
    entry = spec.requirements[0].model_copy(update={"hold_up_envelope": envelope})
    observed = source_observation()
    for native, expected in (
        (observed, "PASS"),
        (observed.model_copy(update={"unconnected_nets": {"open": ("J1.2",)}}), "FAIL"),
    ):
        checks = component_voltage_rating_checks(
            spec.model_copy(update={"requirements": (entry,)}), native
        )
        assert next(c for c in checks if c.id.endswith("/hold-up-load-path")).status == expected
        assert next(c for c in checks if c.id.endswith("/hold-up-duration")).status == (
            "PASS" if expected == "PASS" else "NOT_APPLICABLE"
        )
    for invalid in (load, return_pin.model_copy(update={"reference": "J2", "pin": "J2.2"})):
        with pytest.raises(ValidationError, match="matching load identity"):
            CapacitorHoldUpEnvelope.model_validate(
                {**envelope.model_dump(), "return_endpoint": invalid}
            )
