"""Shared synthetic builders for electrical contract consistency regressions."""

from __future__ import annotations

from typing import Literal

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.can_termination_models import CanTerminationAnalysis
from kicad_tooling.hwrepo.component_rating_models import (
    ComponentPowerRatingAnalysis,
    ComponentPowerRatingRequirement,
    ComponentVoltageRatingAnalysis,
    ComponentVoltageRatingRequirement,
)
from kicad_tooling.hwrepo.connector_contact_rating_models import ConnectorContactRatingAnalysis
from kicad_tooling.hwrepo.control_input_models import ControlInputsAnalysis
from kicad_tooling.hwrepo.digital_peer_voltage_models import DigitalPeerVoltageAnalysis
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from kicad_tooling.hwrepo.grounding_models import GroundDomain, GroundingAnalysis
from kicad_tooling.hwrepo.i2c_pullup_models import I2cPullupAnalysis
from kicad_tooling.hwrepo.mosfet_stress_models import MosfetStressAnalysis
from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from kicad_tooling.hwrepo.pcb_test_access_models import TestAccessAnalysis
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)
from kicad_tooling.hwrepo.power_connectivity_models import (
    PowerConnectivityAnalysis,
    PowerConnectivityRailRequirement,
    PowerLoadConnectivityRequirement,
    PowerPinEndpointRequirement,
    PowerSourceGroupRequirement,
)
from kicad_tooling.hwrepo.rs485_models import Rs485Analysis
from kicad_tooling.hwrepo.serial_peer_models import SerialPeerAnalysis
from kicad_tooling.hwrepo.spi_models import SpiAnalysis
from kicad_tooling.hwrepo.usb_c_models import UsbCAnalysis

Topology = Literal["common_net", "separate_nets", "assigned", "unconnected"]
DomainSpec = tuple[str, tuple[str, ...]]


def grounding_requirement(*domains: DomainSpec) -> GroundingAnalysis:
    return GroundingAnalysis(
        basis="Synthetic authored grounding domains.",
        domains=tuple(GroundDomain(net=net, pins=pins) for net, pins in domains),
    )


def pin_relationship_rule(
    identifier: str,
    topology: Topology,
    pins: tuple[str, ...],
    *,
    net: str | None = None,
) -> PinRelationshipRule:
    return PinRelationshipRule(
        id=identifier,
        basis=f"Synthetic authored basis for {identifier}.",
        topology=topology,
        pins=pins,
        net=net,
    )


def pin_connectivity_requirement(*rules: PinRelationshipRule) -> PinConnectivityAnalysis:
    return PinConnectivityAnalysis(
        basis="Synthetic authored pin relationships.",
        rules=rules,
    )


def component_voltage_requirement(
    reference: str,
    nets: tuple[str, str],
    *,
    identifier: str | None = None,
    pins: tuple[str, str] | None = None,
) -> ComponentVoltageRatingRequirement:
    return ComponentVoltageRatingRequirement(
        id=identifier or f"{reference.casefold()}-voltage",
        reference=reference,
        expected_symbol="Synthetic:TwoPinPart",
        expected_footprint="Synthetic:TwoPinFootprint",
        expected_part_id=f"SYN-{reference}",
        pins=pins or (f"{reference}.1", f"{reference}.2"),
        nets=nets,
        rated_working_voltage_v=50,
        maximum_expected_voltage_v=24,
        maximum_utilization_fraction=0.8,
        rating_source="Synthetic tooling fixture rating source",
        rating_conditions="Synthetic rated operating conditions",
        stress_basis="Synthetic project-authored voltage envelope",
    )


def component_voltage_ratings(
    *requirements: ComponentVoltageRatingRequirement,
) -> ComponentVoltageRatingAnalysis:
    return ComponentVoltageRatingAnalysis(
        basis="Synthetic reviewed component voltage rating map.",
        requirements=requirements,
    )


def component_power_requirement(
    reference: str,
    nets: tuple[str, str],
    *,
    identifier: str | None = None,
) -> ComponentPowerRatingRequirement:
    return ComponentPowerRatingRequirement(
        id=identifier or f"{reference.casefold()}-power",
        reference=reference,
        expected_symbol="Synthetic:TwoPinPart",
        expected_footprint="Synthetic:TwoPinFootprint",
        expected_part_id=f"SYN-{reference}",
        pins=(f"{reference}.1", f"{reference}.2"),
        nets=nets,
        rated_power_w=1,
        derated_allowable_power_w=0.8,
        maximum_expected_power_w=0.2,
        maximum_utilization_fraction=0.25,
        rating_source="Synthetic tooling fixture rating source",
        rating_conditions="Synthetic rated operating conditions",
        derating_basis="Synthetic project-authored thermal limit",
        stress_basis="Synthetic project-authored power envelope",
    )


def component_power_ratings(
    *requirements: ComponentPowerRatingRequirement,
) -> ComponentPowerRatingAnalysis:
    return ComponentPowerRatingAnalysis(
        basis="Synthetic reviewed component power rating map.",
        requirements=requirements,
    )


def electrical_analysis_contract(
    grounding: GroundingAnalysis | AnalysisNotApplicable | AnalysisPending,
    pin_connectivity: PinConnectivityAnalysis | AnalysisNotApplicable | AnalysisPending | None,
    power_connectivity: (
        PowerConnectivityAnalysis | AnalysisNotApplicable | AnalysisPending | None
    ) = None,
    component_voltage_ratings: (
        ComponentVoltageRatingAnalysis | AnalysisNotApplicable | AnalysisPending | None
    ) = None,
    component_power_ratings: (
        ComponentPowerRatingAnalysis | AnalysisNotApplicable | AnalysisPending | None
    ) = None,
    connector_contact_ratings: (
        ConnectorContactRatingAnalysis | AnalysisNotApplicable | AnalysisPending | None
    ) = None,
    mosfet_stress: MosfetStressAnalysis | AnalysisNotApplicable | AnalysisPending | None = None,
    i2c_pullups: I2cPullupAnalysis | AnalysisNotApplicable | AnalysisPending | None = None,
    control_inputs: ControlInputsAnalysis | AnalysisNotApplicable | AnalysisPending | None = None,
    can_termination: CanTerminationAnalysis | AnalysisNotApplicable | AnalysisPending | None = None,
    rs485: Rs485Analysis | AnalysisNotApplicable | AnalysisPending | None = None,
    usb_c: UsbCAnalysis | AnalysisNotApplicable | AnalysisPending | None = None,
    serial_peers: SerialPeerAnalysis | AnalysisNotApplicable | AnalysisPending | None = None,
    spi: SpiAnalysis | AnalysisNotApplicable | AnalysisPending | None = None,
    digital_peer_voltages: (
        DigitalPeerVoltageAnalysis | AnalysisNotApplicable | AnalysisPending | None
    ) = None,
    test_access: TestAccessAnalysis | AnalysisNotApplicable | AnalysisPending | None = None,
    pcb_return_paths: (
        PcbReturnPathsAnalysis | AnalysisNotApplicable | AnalysisPending | None
    ) = None,
) -> ElectricalAnalysisContract:
    not_applicable = AnalysisNotApplicable(
        mode="not_applicable",
        reason="Not used by the synthetic consistency fixture.",
    )
    return ElectricalAnalysisContract(
        project_id="synthetic-contract-consistency",
        ngspice_version="not invoked in this fixture",
        grounding=grounding,
        pin_connectivity=pin_connectivity,
        power_connectivity=power_connectivity,
        component_voltage_ratings=component_voltage_ratings,
        component_power_ratings=component_power_ratings,
        connector_contact_ratings=connector_contact_ratings,
        mosfet_stress=mosfet_stress,
        i2c_pullups=i2c_pullups,
        control_inputs=control_inputs,
        can_termination=can_termination,
        rs485=rs485,
        usb_c=usb_c,
        serial_peers=serial_peers,
        spi=spi,
        digital_peer_voltages=digital_peer_voltages,
        test_access=test_access,
        pcb_return_paths=(
            pcb_return_paths
            if pcb_return_paths is not None
            else AnalysisPending(reason="Synthetic PCB return mapping is not complete.")
        ),
        power=not_applicable,
        high_frequency=not_applicable,
    )


def power_source_pin_requirement(pin: str, net: str) -> PowerConnectivityAnalysis:
    """Build a minimal source map that binds one exact pin to one net."""
    reference = pin.rsplit(".", 1)[0]
    return PowerConnectivityAnalysis(
        basis="Synthetic authored power-source pin map.",
        rails=(
            PowerConnectivityRailRequirement(
                id="input",
                basis="Synthetic input rail map.",
                net=net,
                source_groups=(
                    PowerSourceGroupRequirement(
                        id="source",
                        basis="Synthetic source endpoint.",
                        selection="all",
                        endpoints=(
                            PowerPinEndpointRequirement(
                                id="mapped-pin",
                                reference=reference,
                                symbol="Synthetic:PowerEndpoint",
                                footprint="Synthetic:PowerEndpointFootprint",
                                pins=(pin,),
                            ),
                        ),
                    ),
                ),
                loads=(
                    PowerLoadConnectivityRequirement(
                        id="load",
                        basis="Synthetic rail load.",
                        endpoints=(
                            PowerPinEndpointRequirement(
                                id="regulator-input",
                                reference="U40",
                                symbol="Synthetic:Regulator",
                                footprint="Package_SO:SOIC-8",
                                pins=("U40.1",),
                            ),
                        ),
                    ),
                ),
            ),
        ),
    )
