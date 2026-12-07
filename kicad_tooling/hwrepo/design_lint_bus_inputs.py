"""Resolved bus-theme inputs from one observed native netlist."""

from __future__ import annotations

from dataclasses import dataclass

from .bus_signal_pairs import ComplementaryPinFunctionAliasResolution
from .can_peer_reference_scan import CanPeerReferenceScan
from .can_termination_coverage_models import CanTerminationContractCoverageContext
from .connector_coverage_models import ConnectorCoverageReport
from .design_lint_types import Candidate
from .i2c_address_inputs import I2cAddressCandidateInput
from .i2c_peer_reference_scan import I2cPeerReferenceScan
from .i2c_pullup_inputs import I2cPullupSnifferInput
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .pcb_drc_models import PcbDifferentialPairRuleMap
from .rs485_peer_reference_types import Rs485PeerReferenceScan
from .schematic_power_symbol_models import SchematicPowerSymbolNames
from .spi_participants import SpiRosterContext
from .spi_peer_reference_scan import SpiPeerReferenceScan


@dataclass(frozen=True, slots=True)
class BusCandidateInputs:
    """Keep independent I2C authorities alongside other bus observations."""

    observed: NetlistContract
    i2c_address: I2cAddressCandidateInput
    i2c_pullup: I2cPullupSnifferInput
    netlist_sha256: Digest | None = None
    complementary_alias_resolution: ComplementaryPinFunctionAliasResolution | None = None
    i2c_peer_reference_scan: I2cPeerReferenceScan | None = None
    spi_roster: SpiRosterContext | None = None
    spi_peer_reference_scan: SpiPeerReferenceScan | None = None
    can_peer_reference_scan: CanPeerReferenceScan | None = None
    can_termination_coverage: CanTerminationContractCoverageContext | None = None
    rs485_peer_reference_scan: Rs485PeerReferenceScan | None = None
    component_peer_findings: tuple[Candidate, ...] = ()
    pcb_differential_pair_rule_map: PcbDifferentialPairRuleMap | None = None
    reviewed_connector_references: tuple[str, ...] = ()
    connector_coverage: ConnectorCoverageReport | None = None
    schematic_power_symbols: SchematicPowerSymbolNames | None = None

    def __post_init__(self) -> None:
        if self.schematic_power_symbols is not None and (
            self.netlist_sha256 is None
            or self.schematic_power_symbols.netlist_sha256 != self.netlist_sha256
        ):
            raise ValueError("Power-symbol context must bind the current native netlist")
        for observed in (self.i2c_address.observed, self.i2c_pullup.observed):
            if observed is not self.observed and observed != self.observed:
                raise ValueError("Bus candidate inputs must share one observed native netlist")
