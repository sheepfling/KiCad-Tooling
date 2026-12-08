"""Cross-check digital-peer voltage pin maps against other electrical maps."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.electrical_digital_peer_voltage_contract_assignments import (
    digital_peer_voltage_authored_pin_net_assignments,
)
from tests.design_lint_fixtures.peers import spi_peer_voltage_map
from tests.electrical_contract_consistency_support import (
    component_voltage_ratings,
    component_voltage_requirement,
    electrical_analysis_contract,
    grounding_requirement,
    power_source_pin_requirement,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.interface_lint,
    pytest.mark.power_lint,
    pytest.mark.return_path_lint,
]


def test_digital_peer_adapter_projects_each_driver_and_receiver_assignment() -> None:
    analysis = spi_peer_voltage_map(pins=(("U1.1", "U2.1"), ("U1.2", "U2.2")))

    assignments = digital_peer_voltage_authored_pin_net_assignments(analysis)

    assert [(item.pin, item.net) for item in assignments] == [
        ("U1.1", "SPI_SCK"),
        ("U2.1", "SPI_SCK"),
        ("U1.2", "SPI_MOSI"),
        ("U2.2", "SPI_MOSI"),
    ]
    assert assignments[1].source == "digital peer voltage link 'spi-peer-1' receiver pin map"


def test_digital_peer_pin_map_cannot_conflict_with_grounding() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("GND", ("U1.1",))),
            None,
            digital_peer_voltages=spi_peer_voltage_map(),
        )

    message = str(error.value)
    assert "Exact pin/net and grounding requirements conflict for pin 'U1.1'" in message
    assert "digital peer voltage link 'spi-peer-1' driver pin map" in message


def test_digital_peer_pin_map_cannot_conflict_with_power_connectivity() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            power_connectivity=power_source_pin_requirement("U2.1", "VDDIO"),
            digital_peer_voltages=spi_peer_voltage_map(),
        )

    message = str(error.value)
    assert "Exact pin/net and power-connectivity requirements conflict for pin 'U2.1'" in message
    assert "digital peer voltage link 'spi-peer-1' receiver pin map" in message


def test_digital_peer_pin_map_cannot_conflict_with_component_rating() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            component_voltage_ratings=component_voltage_ratings(
                component_voltage_requirement("U2", ("WRONG_NET", "OTHER"), pins=("U2.1", "U2.2"))
            ),
            digital_peer_voltages=spi_peer_voltage_map(),
        )

    message = str(error.value)
    assert "Exact pin/net requirements conflict for pin 'U2.1'" in message
    assert "digital peer voltage link 'spi-peer-1' receiver pin map" in message
    assert "'WRONG_NET'" in message


@pytest.mark.parametrize(
    "analysis",
    (
        None,
        AnalysisPending(mode="pending", reason="Synthetic digital-peer map is pending."),
        AnalysisNotApplicable(
            mode="not_applicable", reason="Synthetic project has no digital-peer map."
        ),
    ),
)
def test_absent_pending_and_not_applicable_maps_add_no_pin_assignments(analysis) -> None:
    assert digital_peer_voltage_authored_pin_net_assignments(analysis) == ()
    contract = electrical_analysis_contract(
        grounding_requirement(("GND", ("U1.1",))),
        None,
        digital_peer_voltages=analysis,
    )

    assert contract.digital_peer_voltages is analysis


def test_matching_peer_nets_and_independent_ground_domains_remain_valid() -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(
            ("SPI_SCK", ("U1.1", "U2.1")),
            ("GND_A", ("U1.20",)),
            ("GND_B", ("U2.20",)),
        ),
        None,
        digital_peer_voltages=spi_peer_voltage_map(),
    )

    assert tuple(domain.net for domain in contract.grounding.domains) == (
        "SPI_SCK",
        "GND_A",
        "GND_B",
    )
