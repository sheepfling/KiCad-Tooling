"""Cross-check project-authored SPI pin maps against other electrical maps."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.electrical_spi_contract_assignments import (
    spi_authored_pin_net_assignments,
)
from kicad_tooling.hwrepo.spi_models import (
    SpiAnalysis,
    SpiBiasArrayChannelRequirement,
    SpiBiasResistorArrayRequirement,
)
from tests.electrical_contract_consistency_support import (
    component_voltage_ratings,
    component_voltage_requirement,
    electrical_analysis_contract,
    grounding_requirement,
    power_source_pin_requirement,
)
from tests.electrical_spi_support import spi_requirement

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.interface_lint,
    pytest.mark.power_lint,
    pytest.mark.return_path_lint,
]


def test_spi_adapter_covers_controller_devices_bridges_and_unconnected_boundary() -> None:
    spi = spi_requirement(device2_miso="unconnected", buffered_miso=True)

    assignments = {item.pin: item.net for item in spi_authored_pin_net_assignments(spi)}

    assert assignments["U1.1"] == "SPI_SCK"
    assert assignments["U1.5"] == "SPI_CS1"
    assert assignments["U2.3"] == "SPI_MISO_DEVICE"
    assert assignments["U3.4"] == "SPI_CS1"
    assert assignments["U9.1"] == "SPI_MISO_CONTROLLER"
    assert assignments["U9.2"] == "SPI_MISO_DEVICE"
    assert "U3.3" not in assignments


def test_spi_bias_array_assignments_are_included() -> None:
    base = spi_requirement()
    bias = SpiBiasResistorArrayRequirement(
        reference="R20",
        expected_symbol="Synthetic:ResistorArray",
        expected_footprint="Resistor_SMD:R_Array",
        expected_value="10k",
        basis="Synthetic reviewed chip-select pull-up.",
        channels=(
            SpiBiasArrayChannelRequirement(
                id="cs0",
                signal_pin="R20.1",
                rail_pin="R20.2",
                signal_net="SPI_CS0",
                rail_net="VIO",
                resistance_ohms=10000,
                basis="Synthetic channel map.",
            ),
        ),
        unmapped_pin_reasons={"R20.3": "Unused array contact in this fixture."},
    )
    spi = SpiAnalysis(
        basis=base.basis,
        buses=base.buses,
        chip_select_pullup_arrays=(bias,),
    )

    assignments = {item.pin: item.net for item in spi_authored_pin_net_assignments(spi)}

    assert assignments["R20.1"] == "SPI_CS0"
    assert assignments["R20.2"] == "VIO"
    assert "R20.3" not in assignments


def test_spi_controller_pin_map_cannot_conflict_with_grounding() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("GND", ("U1.1",))),
            None,
            spi=spi_requirement(),
        )

    message = str(error.value)
    assert "Exact pin/net and grounding requirements conflict for pin 'U1.1'" in message
    assert "SPI bus 'control' controller SCK pin map" in message
    assert "'SPI_SCK'" in message
    assert "'GND'" in message


def test_spi_bridge_pin_map_cannot_conflict_with_grounding() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("GND", ("U9.2",))),
            None,
            spi=spi_requirement(buffered_miso=True, device2_miso="not_present"),
        )

    message = str(error.value)
    assert "Exact pin/net and grounding requirements conflict for pin 'U9.2'" in message
    assert "SPI bus 'control' bridge 'U9' miso to pin map" in message


def test_spi_controller_pin_map_cannot_conflict_with_power_connectivity() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            power_connectivity=power_source_pin_requirement("U1.1", "3V3"),
            spi=spi_requirement(),
        )

    message = str(error.value)
    assert "Exact pin/net and power-connectivity requirements conflict for pin 'U1.1'" in message
    assert "SPI bus 'control' controller SCK pin map" in message


def test_spi_device_pin_map_cannot_conflict_with_component_rating_map() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            component_voltage_ratings=component_voltage_ratings(
                component_voltage_requirement(
                    "U2", ("WRONG_NET", "SPI_MOSI"), pins=("U2.1", "U2.2")
                )
            ),
            spi=spi_requirement(),
        )

    message = str(error.value)
    assert "Exact pin/net requirements conflict for pin 'U2.1'" in message
    assert "SPI bus 'control' device 'sensor' SCK pin map" in message
    assert "'WRONG_NET'" in message


@pytest.mark.parametrize(
    "spi_state",
    (
        None,
        AnalysisPending(mode="pending", reason="Synthetic SPI map is pending review."),
        AnalysisNotApplicable(mode="not_applicable", reason="Synthetic board has no SPI bus."),
    ),
)
def test_absent_pending_and_not_applicable_spi_maps_add_no_assignments(spi_state) -> None:
    assert spi_authored_pin_net_assignments(spi_state) == ()
    contract = electrical_analysis_contract(
        grounding_requirement(("GND", ("U1.1",))),
        None,
        spi=spi_state,
    )
    assert contract.spi == spi_state


def test_unrelated_separate_ground_domains_are_preserved() -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("GND_A", ("U1.20",)), ("GND_B", ("U2.20",))),
        None,
        spi=spi_requirement(),
    )

    assert contract.grounding.domains[0].net == "GND_A"
    assert contract.grounding.domains[1].net == "GND_B"
