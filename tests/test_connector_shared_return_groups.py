"""Check authored return groups across different connector interfaces."""

import pytest

from kicad_tooling.hwrepo.connector_return_distribution import (
    scan_connector_return_distribution_map,
)
from kicad_tooling.hwrepo.connector_return_distribution_models import (
    ConnectorReturnDistributionMap,
    ConnectorReturnDistributionRequirement,
)
from tests.design_lint_fixtures.connector_return_distribution import (
    connector_coverage,
    observed_link,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.return_path_lint]


@pytest.mark.design_lint_rule(rule_id="connector.return_distribution")
@pytest.mark.parametrize("shared", (False, True), ids=("split", "shared"))
@pytest.mark.parametrize("grouped", (False, True), ids=("independent", "grouped"))
def test_different_interfaces_share_only_when_grouped(shared: bool, grouped: bool) -> None:
    coverage = connector_coverage(("signal", "return"))
    (first,) = coverage.entries
    second = first.model_copy(
        update={
            "reference": "J2",
            "interface_id": "serial-link",
            "mapped_pins": tuple(
                pin.model_copy(
                    update={
                        "component_pin": pin.component_pin.replace("J1.", "J2."),
                        "nets": ("NET_02" if shared else "SERIAL_RETURN",)
                        if pin.role == "return"
                        else pin.nets,
                    }
                )
                for pin in first.mapped_pins
            ),
        }
    )
    requirements = ConnectorReturnDistributionMap(
        requirements=tuple(
            ConnectorReturnDistributionRequirement(
                id=interface,
                interface_id=interface,
                minimum_signal_pin_count=1,
                maximum_signal_to_return_ratio=1,
                minimum_connected_return_pins=1,
                require_common_return_net=True,
                require_shared_return_net=True,
                shared_return_group="board-return" if grouped else None,
                basis="Synthetic authored shared return",
            )
            for interface in ("synthetic-link", "serial-link")
        )
    )
    report = scan_connector_return_distribution_map(
        requirements,
        coverage.model_copy(update={"entries": (first, second)}),
        "e" * 64,
        observed_link(("signal", "return")),
    )
    expected = "INCOMPLETE" if not grouped else "COMPLETE" if shared else "OUT_OF_RANGE"
    assert tuple(entry.status for entry in report.entries) == (expected, expected)
    if grouped:
        assert all(entry.return_peer_connectors == ("J1", "J2") for entry in report.entries)
        assert all(
            entry.shared_return_nets == (("NET_02",) if shared else ()) for entry in report.entries
        )


@pytest.mark.design_lint_rule(rule_id="connector.return_distribution")
@pytest.mark.parametrize("expected", (("J1", "J2"), ("J1", "J2", "J3")))
def test_expected_shared_connector_inventory(expected: tuple[str, ...]) -> None:
    coverage = connector_coverage(("signal", "return"))
    (first,) = coverage.entries
    second = first.model_copy(
        update={
            "reference": "J2",
            "mapped_pins": tuple(
                pin.model_copy(update={"component_pin": pin.component_pin.replace("J1.", "J2.")})
                for pin in first.mapped_pins
            ),
        }
    )
    requirement = ConnectorReturnDistributionRequirement(
        id="synthetic",
        interface_id="synthetic-link",
        minimum_signal_pin_count=1,
        maximum_signal_to_return_ratio=1,
        minimum_connected_return_pins=1,
        require_common_return_net=True,
        require_shared_return_net=True,
        expected_shared_connectors=expected,
        basis="Synthetic inventory",
    )
    report = scan_connector_return_distribution_map(
        ConnectorReturnDistributionMap(requirements=(requirement,)),
        coverage.model_copy(update={"entries": (first, second)}),
        "e" * 64,
        observed_link(("signal", "return")),
    )
    missing = ("J3",) if "J3" in expected else ()
    assert all(entry.missing_shared_connectors == missing for entry in report.entries)
    assert all(
        entry.status == ("INCOMPLETE" if missing else "COMPLETE") for entry in report.entries
    )
