"""Typed project contract for electrical-analysis checks."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, model_validator

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.electrical_simulation_models import (
    HighFrequencyAnalysis,
    PowerAnalysis,
    SimulationModel,
)
from kicad_tooling.hwrepo.power_connectivity_models import PowerConnectivityAnalysis

from .authored_pin_net_assignment import AuthoredPinNetAssignment
from .can_termination_models import CanTerminationAnalysis
from .component_rating_models import (
    ComponentPowerRatingAnalysis,
    ComponentVoltageRatingAnalysis,
)
from .connector_contact_rating_models import ConnectorContactRatingAnalysis
from .control_input_models import ControlInputsAnalysis
from .digital_peer_voltage_models import DigitalPeerVoltageAnalysis
from .electrical_can_termination_contract_assignments import (
    can_termination_authored_pin_net_assignments,
)
from .electrical_contract_consistency import (
    validate_exact_assignment_consistency,
    validate_grounding_pin_relationship_consistency,
    validate_grounding_power_consistency,
    validate_power_pin_relationship_consistency,
)
from .electrical_digital_peer_voltage_contract_assignments import (
    digital_peer_voltage_authored_pin_net_assignments,
)
from .electrical_pcb_return_contract_assignments import (
    pcb_return_authored_pin_net_assignments,
)
from .electrical_rating_metadata_consistency import validate_rating_metadata_consistency
from .electrical_rs485_contract_assignments import rs485_authored_pin_net_assignments
from .electrical_serial_peer_contract_assignments import (
    serial_peer_authored_pin_net_assignments,
)
from .electrical_spi_contract_assignments import spi_authored_pin_net_assignments
from .electrical_test_access_contract_assignments import (
    test_access_authored_pin_net_assignments,
)
from .electrical_usb_c_contract_assignments import usb_c_authored_pin_net_assignments
from .grounding_models import GroundingAnalysis
from .i2c_pullup_models import I2cPullupAnalysis
from .model_primitives import Digest, Identifier, NonEmptyText, StrictModel
from .mosfet_stress_models import MosfetStressAnalysis
from .pcb_return_access_identity import validate_return_access_identities
from .pcb_return_path_models import PcbReturnPathsAnalysis
from .pcb_return_power_identity import validate_return_power_identities
from .pcb_test_access_models import TestAccessAnalysis
from .pin_connectivity_models import PinConnectivityAnalysis
from .power_relationship_signatures import validate_power_relationship_signatures
from .rs485_models import Rs485Analysis
from .serial_peer_models import SerialPeerAnalysis
from .spi_models import SpiAnalysis
from .test_access_identity import validate_access_power_identities
from .usb_c_models import UsbCAnalysis


class ElectricalAnalysisContract(StrictModel):
    schema_version: Literal["1"] = "1"
    project_id: Identifier
    ngspice_version: NonEmptyText
    ngspice_source_sha256: Digest | None = None
    grounding: Annotated[
        GroundingAnalysis | AnalysisNotApplicable | AnalysisPending, Field(discriminator="mode")
    ]
    pcb_return_paths: Annotated[
        PcbReturnPathsAnalysis | AnalysisNotApplicable | AnalysisPending,
        Field(discriminator="mode"),
    ] = Field(
        default_factory=lambda: AnalysisPending(
            reason="Review exact PCB return pads, their copper connectivity, and any intentional isolation."
        )
    )
    pin_connectivity: (
        Annotated[
            PinConnectivityAnalysis | AnalysisNotApplicable | AnalysisPending,
            Field(discriminator="mode"),
        ]
        | None
    ) = None
    i2c_pullups: (
        Annotated[
            I2cPullupAnalysis | AnalysisNotApplicable | AnalysisPending,
            Field(discriminator="mode"),
        ]
        | None
    ) = None
    can_termination: (
        Annotated[
            CanTerminationAnalysis | AnalysisNotApplicable | AnalysisPending,
            Field(discriminator="mode"),
        ]
        | None
    ) = None
    usb_c: (
        Annotated[
            UsbCAnalysis | AnalysisNotApplicable | AnalysisPending,
            Field(discriminator="mode"),
        ]
        | None
    ) = None
    spi: (
        Annotated[
            SpiAnalysis | AnalysisNotApplicable | AnalysisPending,
            Field(discriminator="mode"),
        ]
        | None
    ) = None
    serial_peers: (
        Annotated[
            SerialPeerAnalysis | AnalysisNotApplicable | AnalysisPending,
            Field(discriminator="mode"),
        ]
        | None
    ) = None
    digital_peer_voltages: (
        Annotated[
            DigitalPeerVoltageAnalysis | AnalysisNotApplicable | AnalysisPending,
            Field(discriminator="mode"),
        ]
        | None
    ) = None
    component_voltage_ratings: (
        Annotated[
            ComponentVoltageRatingAnalysis | AnalysisNotApplicable | AnalysisPending,
            Field(discriminator="mode"),
        ]
        | None
    ) = None
    component_power_ratings: (
        Annotated[
            ComponentPowerRatingAnalysis | AnalysisNotApplicable | AnalysisPending,
            Field(discriminator="mode"),
        ]
        | None
    ) = None
    connector_contact_ratings: (
        Annotated[
            ConnectorContactRatingAnalysis | AnalysisNotApplicable | AnalysisPending,
            Field(discriminator="mode"),
        ]
        | None
    ) = None
    mosfet_stress: (
        Annotated[
            MosfetStressAnalysis | AnalysisNotApplicable | AnalysisPending,
            Field(discriminator="mode"),
        ]
        | None
    ) = None
    rs485: (
        Annotated[
            Rs485Analysis | AnalysisNotApplicable | AnalysisPending,
            Field(discriminator="mode"),
        ]
        | None
    ) = None
    control_inputs: (
        Annotated[
            ControlInputsAnalysis | AnalysisNotApplicable | AnalysisPending,
            Field(discriminator="mode"),
        ]
        | None
    ) = None
    test_access: (
        Annotated[
            TestAccessAnalysis | AnalysisNotApplicable | AnalysisPending,
            Field(discriminator="mode"),
        ]
        | None
    ) = None
    power: Annotated[
        PowerAnalysis | AnalysisNotApplicable | AnalysisPending, Field(discriminator="mode")
    ]
    power_connectivity: (
        Annotated[
            PowerConnectivityAnalysis | AnalysisNotApplicable | AnalysisPending,
            Field(discriminator="mode"),
        ]
        | None
    ) = None
    high_frequency: Annotated[
        HighFrequencyAnalysis | AnalysisNotApplicable | AnalysisPending, Field(discriminator="mode")
    ]

    def additional_pin_assignments(self) -> tuple[AuthoredPinNetAssignment, ...]:
        """Collect exact assignments authored by the other analysis lanes."""
        return (
            can_termination_authored_pin_net_assignments(self.can_termination)
            + rs485_authored_pin_net_assignments(self.rs485)
            + serial_peer_authored_pin_net_assignments(self.serial_peers)
            + digital_peer_voltage_authored_pin_net_assignments(self.digital_peer_voltages)
            + spi_authored_pin_net_assignments(self.spi)
            + usb_c_authored_pin_net_assignments(self.usb_c)
            + test_access_authored_pin_net_assignments(self.test_access)
            + pcb_return_authored_pin_net_assignments(self.pcb_return_paths)
        )

    @model_validator(mode="after")
    def unique_cases(self) -> ElectricalAnalysisContract:
        cases: list[SimulationModel] = []
        power: PowerAnalysis | AnalysisNotApplicable | AnalysisPending = self.power
        high_frequency: HighFrequencyAnalysis | AnalysisNotApplicable | AnalysisPending = (
            self.high_frequency
        )
        power_connectivity: (
            PowerConnectivityAnalysis | AnalysisNotApplicable | AnalysisPending | None
        ) = self.power_connectivity
        if isinstance(power, PowerAnalysis):
            cases.extend((*power.startup, *power.steady_state))
        if isinstance(high_frequency, HighFrequencyAnalysis):
            cases.extend((*high_frequency.sweeps, *high_frequency.waveforms))
        if len({case.id.casefold() for case in cases}) != len(cases):
            raise ValueError("Simulation IDs must be unique across all lanes")
        if isinstance(power_connectivity, PowerConnectivityAnalysis) and isinstance(
            power, PowerAnalysis
        ):
            budget_rails = {rail.id: {load.id for load in rail.loads} for rail in power.rails}
            mapped_rails = {
                rail.id: {load.id for load in rail.loads} for rail in power_connectivity.rails
            }
            if set(mapped_rails) != set(budget_rails):
                raise ValueError(
                    "Power connectivity rail IDs must cover the authored power budget rails"
                )
            if mapped_rails != budget_rails:
                raise ValueError(
                    "Power connectivity load IDs must match the authored rail budget loads"
                )
        validate_grounding_pin_relationship_consistency(self.grounding, self.pin_connectivity)
        validate_grounding_power_consistency(self.grounding, self.power_connectivity)
        validate_power_pin_relationship_consistency(self.power_connectivity, self.pin_connectivity)
        validate_power_relationship_signatures(self.power_connectivity, self.pin_connectivity)
        validate_rating_metadata_consistency(
            self.component_voltage_ratings
            if isinstance(self.component_voltage_ratings, ComponentVoltageRatingAnalysis)
            else None,
            self.component_power_ratings
            if isinstance(self.component_power_ratings, ComponentPowerRatingAnalysis)
            else None,
            self.pin_connectivity
            if isinstance(self.pin_connectivity, PinConnectivityAnalysis)
            else None,
            self.mosfet_stress if isinstance(self.mosfet_stress, MosfetStressAnalysis) else None,
            self.connector_contact_ratings
            if isinstance(self.connector_contact_ratings, ConnectorContactRatingAnalysis)
            else None,
            power_connectivity=self.power_connectivity
            if isinstance(self.power_connectivity, PowerConnectivityAnalysis)
            else None,
        )
        validate_exact_assignment_consistency(
            self.grounding,
            self.power_connectivity,
            self.component_voltage_ratings,
            self.component_power_ratings,
            self.connector_contact_ratings,
            self.mosfet_stress,
            self.i2c_pullups,
            self.control_inputs,
            self.additional_pin_assignments(),
            pin_connectivity=self.pin_connectivity,
        )
        if isinstance(self.test_access, TestAccessAnalysis) and isinstance(
            power_connectivity, PowerConnectivityAnalysis
        ):
            validate_access_power_identities(self.test_access.decisions, power_connectivity)
        if isinstance(self.pcb_return_paths, PcbReturnPathsAnalysis) and isinstance(
            power_connectivity, PowerConnectivityAnalysis
        ):
            validate_return_power_identities(self.pcb_return_paths, power_connectivity)
        if isinstance(self.pcb_return_paths, PcbReturnPathsAnalysis) and isinstance(
            self.test_access, TestAccessAnalysis
        ):
            validate_return_access_identities(self.pcb_return_paths, self.test_access)
        return self
