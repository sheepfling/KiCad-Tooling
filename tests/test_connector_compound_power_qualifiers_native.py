"""Exact-version native regression for compound connector power qualifiers."""

from __future__ import annotations

import os

import pytest

from kicad_tooling.ci_hosted_connector_return_context import (
    prepare_connector_return_fixture_context,
)
from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.hwrepo.electrical import selected_config
from tests.support import reference_root

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
        reason="native connector fixtures run in the digest-pinned acceptance lane",
    ),
]

RULE_ID = "connector.repeated_pin_function"
FAULT_CASE = "power-control-qualifiers-fault"
CONTROL_CASE = "power-control-qualifiers-control"


@pytest.fixture(scope="module")
def qualifier_native_contexts():
    """Export only the qualifier fault/control pair on both pinned versions."""
    root = reference_root()
    contexts = {}
    for project, version in (
        ("controller", "10.0.0"),
        ("raspberry-pi-status-led", "10.0.5"),
    ):
        config = selected_config(root, project)
        if config.kicad_version != version:
            raise AssertionError(
                f"{project} selected KiCad {config.kicad_version}; expected {version}"
            )
        contexts[version] = prepare_connector_return_fixture_context(
            root,
            project=project,
            image=config.image,
            log=HostedLog(root, f"native-connector-power-qualifiers-{version}"),
            case_names=(FAULT_CASE, CONTROL_CASE),
            stage_prefix="connector-power-control-qualifiers",
        )
    return contexts


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
def test_compound_supply_control_qualifiers_are_source_bound_native_controls(
    qualifier_native_contexts, version: str
) -> None:
    context = qualifier_native_contexts[version]
    fault_report = context.reports[FAULT_CASE, "first"]
    control_report = context.reports[CONTROL_CASE, "first"]
    assert fault_report.status == control_report.status == "PASS"
    assert not fault_report.findings
    assert not control_report.findings

    fault = context.observed_contracts[FAULT_CASE, "first"]
    control = context.observed_contracts[CONTROL_CASE, "first"]
    assert {
        pin: fault.pin_functions[pin]
        for pin in ("J1.1", "J1.2", "J1.4", "J2.7", "J2.9", "J2.10", "J3.1")
    } == {
        "J1.1": "USB_VCC",
        "J1.2": "USB_3V3",
        "J1.4": "USB_GND",
        "J2.7": "SERIAL_RETURN",
        "J2.9": "SERIAL_VCC_EN",
        "J2.10": "SERIAL_3V3_PG",
        "J3.1": "USB_SHIELD_GND",
    }
    assert fault.nets["USB_SUPPLY"] == ("J1.1",)
    assert fault.nets["SERIAL_SUPPLY"] == ("J2.9",)
    assert fault.nets["USB_AUX_SUPPLY"] == ("J1.2",)
    assert fault.nets["SERIAL_AUX_SUPPLY"] == ("J2.10",)
    assert control.nets["COMMON_SUPPLY"] == ("J1.1", "J2.9")
    assert control.nets["COMMON_AUX_SUPPLY"] == ("J1.2", "J2.10")
    assert control.nets["COMMON_RETURN"] == ("J1.4", "J2.7")
    assert control.nets["CHASSIS"] == ("J3.1",)

    for case in (FAULT_CASE, CONTROL_CASE):
        assert context.source_hashes[case]
        assert (
            context.normalized_netlist_hashes[case, "first"]
            == context.normalized_netlist_hashes[case, "repeat"]
        )
