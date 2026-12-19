"""Typed source and report projections for unconnected connector pins."""

from __future__ import annotations

from typing import Literal, cast

import pytest

from kicad_tooling.hwrepo.connector_open_pin_scan import ConnectorOpenPinScan
from kicad_tooling.hwrepo.connector_return_pins import (
    UnconnectedConnectorPinCategory,
    UnconnectedConnectorPinRoleSource,
    UnconnectedGenericPowerInputConnectorPin,
    UnconnectedGenericPowerOutputConnectorPin,
    UnconnectedNamedConnectorPin,
)
from kicad_tooling.hwrepo.design_lint_connector_unconnected_pin_candidate_evidence import (
    UnconnectedConnectorPinCandidate,
    project_unconnected_connector_pin_evidence,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize(
    ("source", "rule_id", "expected_evidence"),
    [
        (
            UnconnectedNamedConnectorPin(
                pin="J1.1", function="VDD", category="supply", role_source="native_symbol"
            ),
            "connector.unconnected_supply_pin",
            {"J1.1": ()},
        ),
        (
            UnconnectedNamedConnectorPin(
                pin="J1.2",
                function="RETURN",
                category="return",
                role_source="project_interface",
            ),
            "connector.unconnected_return_pin",
            {"J1.2": (), "role_source": ("project interface catalog",)},
        ),
        (
            UnconnectedGenericPowerInputConnectorPin(
                pin="J2.1",
                symbol="Synthetic:GenericPowerInputConnector",
                function="1",
                electrical_type="power_in",
            ),
            "connector.unconnected_power_input",
            {
                "symbol": ("Synthetic:GenericPowerInputConnector",),
                "pin_electrical_type": ("power_in",),
                "J2.1": (),
                "native_pin_function": ("1",),
            },
        ),
        (
            UnconnectedGenericPowerOutputConnectorPin(
                pin="J2.2",
                symbol="Synthetic:GenericPowerOutputConnector",
                function=None,
                electrical_type="power_out",
            ),
            "connector.unconnected_power_output",
            {
                "symbol": ("Synthetic:GenericPowerOutputConnector",),
                "pin_electrical_type": ("power_out",),
                "J2.2": (),
            },
        ),
    ],
)
def test_connector_pin_projections_preserve_wire_fields(
    source: (
        UnconnectedNamedConnectorPin
        | UnconnectedGenericPowerInputConnectorPin
        | UnconnectedGenericPowerOutputConnectorPin
    ),
    rule_id: str,
    expected_evidence: dict[str, tuple[str, ...]],
) -> None:
    projection = project_unconnected_connector_pin_evidence(source)
    assert projection.rule_id == rule_id
    assert projection.evidence == expected_evidence


def test_connector_pin_projection_rejects_invalid_roles_and_candidate_drift() -> None:
    invalid_category = UnconnectedNamedConnectorPin(
        pin="J1.1",
        function="VDD",
        category=cast(UnconnectedConnectorPinCategory, "signal"),
    )
    invalid_role_source = UnconnectedNamedConnectorPin(
        pin="J1.2",
        function="GND",
        category="return",
        role_source=cast(UnconnectedConnectorPinRoleSource, "inferred"),
    )
    invalid_power_type = UnconnectedGenericPowerInputConnectorPin(
        pin="J2.1",
        symbol="Synthetic:GenericPowerInputConnector",
        function="1",
        electrical_type=cast(Literal["power_in"], "power_out"),
    )

    with pytest.raises(ValueError, match="supply or return category"):
        project_unconnected_connector_pin_evidence(invalid_category)
    with pytest.raises(ValueError, match="unsupported role source"):
        project_unconnected_connector_pin_evidence(invalid_role_source)
    with pytest.raises(ValueError, match="power_in role"):
        project_unconnected_connector_pin_evidence(invalid_power_type)

    valid_source = UnconnectedNamedConnectorPin(pin="J1.1", function="VDD", category="supply")
    from tests.design_lint_fixtures.connector_power_cases import named_connector_power_pin_cases

    with pytest.raises(ValueError, match="rule must match"):
        UnconnectedConnectorPinCandidate(
            rule_id="connector.unconnected_return_pin",
            subject="J1.1: VDD",
            message="Review the open pin.",
            evidence={"J1.1": ()},
            source_evidence=valid_source,
            scan=ConnectorOpenPinScan(
                named_connector_power_pin_cases()["unconnected-named-supply-fault"]
            ),
        )


def test_connector_candidate_rejects_changed_native_source() -> None:
    from dataclasses import replace

    from kicad_tooling.hwrepo.connector_return_pins import unconnected_named_connector_pins
    from tests.design_lint_fixtures.connector_power_cases import named_connector_power_pin_cases

    cases = named_connector_power_pin_cases()
    observed = cases["unconnected-named-supply-fault"]
    pin = unconnected_named_connector_pins(observed)[0]
    candidate = UnconnectedConnectorPinCandidate.from_source_evidence(
        pin, scan=ConnectorOpenPinScan(observed), subject="Synthetic connector", message="Review"
    )
    with pytest.raises(ValueError, match="current native source"):
        replace(candidate, scan=ConnectorOpenPinScan(cases["unconnected-named-power-control"]))


def test_mapped_connector_candidate_requires_current_role_evidence() -> None:
    from dataclasses import replace

    from kicad_tooling.hwrepo.connector_coverage_models import ConnectorMappedPinEvidence
    from kicad_tooling.hwrepo.connector_return_pins import unconnected_named_connector_pins
    from tests.design_lint_fixtures import generic_connector_power_input_netlist

    observed = generic_connector_power_input_netlist(references=("J1",), function="1")
    reviewed = {
        "J1.1": ConnectorMappedPinEvidence(
            interface_pin_number="1",
            interface_signal="RETURN",
            component_pin="J1.1",
            role="return",
            symbol_function="1",
        )
    }
    pin = unconnected_named_connector_pins(observed, ("J1",), reviewed)[0]
    candidate = UnconnectedConnectorPinCandidate.from_source_evidence(
        pin,
        scan=ConnectorOpenPinScan(observed, ("J1",), reviewed),
        subject="Synthetic mapped connector",
        message="Review",
    )
    with pytest.raises(ValueError, match="current native source"):
        replace(candidate, scan=replace(candidate.scan, reviewed_pins={}))
    with pytest.raises(ValueError, match="current native source"):
        replace(
            candidate,
            scan=replace(
                candidate.scan,
                reviewed_pins={
                    "J1.1": reviewed["J1.1"].model_copy(
                        update={"unconnected_reason": "Reviewed open"}
                    )
                },
            ),
        )


@pytest.mark.parametrize("kind", ("input", "output"))
def test_generic_connector_candidate_rejects_excluded_pin(kind: str) -> None:
    from dataclasses import replace

    from kicad_tooling.hwrepo.connector_return_pins import (
        unconnected_generic_power_input_connector_pins,
        unconnected_generic_power_output_connector_pins,
    )
    from tests.design_lint_fixtures import (
        generic_connector_power_input_netlist,
        generic_connector_power_output_netlist,
    )

    observed = (
        generic_connector_power_input_netlist(references=("J1",))
        if kind == "input"
        else generic_connector_power_output_netlist(references=("J1",))
    )
    scan = (
        unconnected_generic_power_input_connector_pins
        if kind == "input"
        else unconnected_generic_power_output_connector_pins
    )
    pin = scan(observed)[0]
    candidate = UnconnectedConnectorPinCandidate.from_source_evidence(
        pin, scan=ConnectorOpenPinScan(observed), subject="Synthetic connector", message="Review"
    )
    with pytest.raises(ValueError, match="current native source"):
        replace(candidate, excluded_pins=frozenset((pin.pin,)))
