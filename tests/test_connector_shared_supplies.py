"""Explicit shared supply requirements cover power-only connector groups."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_return_distribution import (
    scan_connector_return_distribution_map,
)
from kicad_tooling.hwrepo.connector_return_distribution_models import (
    ConnectorReturnDistributionMap,
    ConnectorReturnDistributionRequirement,
)
from tests.design_lint_fixtures.connector_return_distribution import connector_coverage
from tests.test_connector_shared_return_groups import _two_connector_source

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.return_path_lint,
    pytest.mark.design_lint_rule(rule_id="connector.return_distribution"),
]


@pytest.mark.parametrize("shared", (False, True))
@pytest.mark.parametrize("required", (False, True))
def test_shared_supply_group(shared: bool, required: bool) -> None:
    coverage = connector_coverage(("signal", "return"))
    (first,) = coverage.entries
    first = first.model_copy(
        update={
            "mapped_pins": tuple(
                pin.model_copy(update={"role": "supply" if pin.role == "return" else "other"})
                for pin in first.mapped_pins
            )
        }
    )
    second_net = "NET_02" if shared else "OTHER"
    second = first.model_copy(
        update={
            "reference": "J2",
            "mapped_pins": tuple(
                pin.model_copy(
                    update={
                        "component_pin": pin.component_pin.replace("J1.", "J2."),
                        "nets": (second_net,) if pin.role == "supply" else pin.nets,
                    }
                )
                for pin in first.mapped_pins
            ),
        }
    )
    spec = ConnectorReturnDistributionRequirement(
        id="supply",
        interface_id="synthetic-link",
        minimum_signal_pin_count=1,
        maximum_signal_to_return_ratio=1,
        minimum_connected_supply_pins=1,
        require_common_supply_net=required,
        require_shared_supply_net=required,
        basis="Synthetic reviewed power rail",
    )
    report = scan_connector_return_distribution_map(
        ConnectorReturnDistributionMap(requirements=(spec,)),
        coverage.model_copy(update={"entries": (first, second)}),
        "e" * 64,
        _two_connector_source(second_net),
    )
    expected = "OUT_OF_RANGE" if required and not shared else "BELOW_SCOPE"
    for entry in report.entries:
        assert entry.status == expected
        assert bool(entry.shared_supply_nets) == (required and shared)
        assert type(entry).model_validate(entry.model_dump()) == entry
    assert type(report).model_validate(report.model_dump()) == report
    if required and not shared:
        forged = report.entries[0].model_copy(update={"supply_peer_connectors": ("J1", "J9")})
        with pytest.raises(ValidationError, match="must match observed"):
            type(report).model_validate(
                {**report.model_dump(), "entries": (forged, report.entries[1])}
            )


def test_shared_supply_requires_common_net_policy() -> None:
    with pytest.raises(ValidationError, match="requires common supply"):
        ConnectorReturnDistributionRequirement(
            id="supply",
            interface_id="synthetic-link",
            minimum_signal_pin_count=1,
            maximum_signal_to_return_ratio=1,
            require_shared_supply_net=True,
            basis="Synthetic invalid policy",
        )


@pytest.mark.parametrize("expected", (("J1", "J2"), ("J1", "J2", "J3")))
def test_expected_supply_peers_cannot_disappear(expected: tuple[str, ...]) -> None:
    coverage = connector_coverage(("signal", "return"))
    (first,) = coverage.entries
    first = first.model_copy(
        update={
            "mapped_pins": tuple(
                pin.model_copy(update={"role": "supply" if pin.role == "return" else "other"})
                for pin in first.mapped_pins
            )
        }
    )
    second = first.model_copy(
        update={
            "reference": "J2",
            "mapped_pins": tuple(
                pin.model_copy(update={"component_pin": pin.component_pin.replace("J1.", "J2.")})
                for pin in first.mapped_pins
            ),
        }
    )
    spec = ConnectorReturnDistributionRequirement(
        id="supply",
        interface_id="synthetic-link",
        minimum_signal_pin_count=1,
        maximum_signal_to_return_ratio=1,
        minimum_connected_supply_pins=1,
        require_common_supply_net=True,
        require_shared_supply_net=True,
        expected_supply_connectors=expected,
        basis="Synthetic expected rail inventory",
    )
    report = scan_connector_return_distribution_map(
        ConnectorReturnDistributionMap(requirements=(spec,)),
        coverage.model_copy(update={"entries": (first, second)}),
        "e" * 64,
        _two_connector_source("NET_02"),
    )
    missing = ("J3",) if "J3" in expected else ()
    for entry in report.entries:
        assert entry.missing_supply_connectors == missing
        assert entry.status == ("INCOMPLETE" if missing else "BELOW_SCOPE")
        assert entry.shared_supply_nets == (() if missing else ("NET_02",))
    assert type(report).model_validate(report.model_dump()) == report


@pytest.mark.parametrize("grouped", (False, True))
def test_supply_groups_across_interfaces_are_explicit(grouped: bool) -> None:
    coverage = connector_coverage(("signal", "return"))
    (first,) = coverage.entries
    first = first.model_copy(
        update={
            "mapped_pins": tuple(
                pin.model_copy(update={"role": "supply" if pin.role == "return" else "other"})
                for pin in first.mapped_pins
            )
        }
    )
    second = first.model_copy(
        update={
            "reference": "J2",
            "interface_id": "serial-link",
            "mapped_pins": tuple(
                pin.model_copy(
                    update={
                        "component_pin": pin.component_pin.replace("J1.", "J2."),
                        "nets": ("OTHER",) if pin.role == "supply" else pin.nets,
                    }
                )
                for pin in first.mapped_pins
            ),
        }
    )
    specs = ConnectorReturnDistributionMap(
        requirements=tuple(
            ConnectorReturnDistributionRequirement(
                id=name,
                interface_id=name,
                minimum_signal_pin_count=1,
                maximum_signal_to_return_ratio=1,
                minimum_connected_supply_pins=1,
                require_common_supply_net=True,
                require_shared_supply_net=True,
                shared_supply_group="rail" if grouped else None,
                basis="Synthetic rail scope",
            )
            for name in ("synthetic-link", "serial-link")
        )
    )
    report = scan_connector_return_distribution_map(
        specs,
        coverage.model_copy(update={"entries": (first, second)}),
        "e" * 64,
        _two_connector_source("OTHER"),
    )
    assert all(
        entry.status == ("OUT_OF_RANGE" if grouped else "INCOMPLETE") for entry in report.entries
    )
