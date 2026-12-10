"""Replay netlist-backed electrical requirements in report order."""

from __future__ import annotations

from pathlib import Path

import kicad_tooling.hwrepo.electrical_analysis_contract_models as electrical_contracts

from .analysis_state_models import AnalysisNotApplicable, AnalysisPending
from .can_termination_contract import can_termination_checks
from .component_power_ratings import component_power_rating_checks
from .component_voltage_ratings import component_voltage_rating_checks
from .connector_contact_ratings import connector_contact_rating_checks
from .control_input_checks import control_input_checks
from .digital_peer_voltages import digital_peer_voltage_checks
from .discovery import ProjectConfig
from .electrical import (
    grounding_checks,
    pin_relationship_checks,
    production_pin_connectivity_required,
)
from .electrical_analysis_contract_models import ElectricalAnalysisContract
from .electrical_report_models import ElectricalCheck
from .i2c_pullup_contract import i2c_pullup_checks
from .model_primitives import Digest
from .mosfet_stress import mosfet_stress_checks
from .netlist_contract_models import NetlistContract
from .pin_connectivity_coverage import source_bound_connector_pin_connectivity_coverage_check
from .power_connectivity import power_connectivity_checks
from .power_connectivity_coverage import (
    source_bound_power_connectivity_connector_supply_coverage_check,
)
from .rs485_heuristics import rs485_checks
from .serial_heuristics import serial_peer_checks
from .spi_contract import spi_checks
from .usb_c_contract import usb_c_checks


def _not_applicable_check(check_id: str, reason: str) -> ElectricalCheck:
    return ElectricalCheck(id=check_id, status="NOT_APPLICABLE", detail=reason)


def retained_grounding_checks(
    requirement: (electrical_contracts.GroundingAnalysis | AnalysisNotApplicable | AnalysisPending),
    netlist: NetlistContract | None,
) -> tuple[ElectricalCheck, ...]:
    """Replay authored schematic grounding requirements before PCB checks."""
    match requirement:
        case electrical_contracts.GroundingAnalysis():
            assert netlist is not None
            return grounding_checks(requirement, netlist)
        case AnalysisNotApplicable(reason=reason):
            return (_not_applicable_check("grounding", reason),)
        case AnalysisPending():
            raise ValueError("Grounding requirements remain pending")


def _retained_protocol_checks(
    root: Path,
    config: ProjectConfig,
    contract: ElectricalAnalysisContract,
    netlist: NetlistContract | None,
    netlist_sha256: Digest | None,
    project_manifest_sha256: Digest,
) -> tuple[ElectricalCheck, ...]:
    checks: list[ElectricalCheck] = []
    match contract.pin_connectivity:
        case electrical_contracts.PinConnectivityAnalysis():
            assert netlist is not None
            checks.extend(pin_relationship_checks(contract.pin_connectivity, netlist))
            if (
                production_pin_connectivity_required(config)
                or contract.pin_connectivity.scope == "all_reviewed_connector_pins"
            ):
                checks.append(
                    source_bound_connector_pin_connectivity_coverage_check(
                        root,
                        config,
                        contract.pin_connectivity,
                        netlist,
                        netlist_sha256=netlist_sha256,
                        project_manifest_sha256=project_manifest_sha256,
                    )
                )
        case AnalysisNotApplicable(reason=reason):
            checks.append(_not_applicable_check("pin-connectivity", reason))
            if production_pin_connectivity_required(config):
                checks.append(
                    ElectricalCheck(
                        id="pin-connectivity/connector-coverage",
                        status="NOT_APPLICABLE",
                        detail=(
                            "The project explicitly marked pin-connectivity analysis "
                            f"not applicable: {reason}"
                        ),
                    )
                )
        case AnalysisPending():
            raise ValueError("Pin connectivity requirements remain pending")
        case None:
            if production_pin_connectivity_required(config):
                checks.extend(
                    (
                        ElectricalCheck(
                            id="pin-connectivity",
                            status="NOT_CONFIGURED",
                            detail=(
                                "Production projects must declare exact pin-relationship rules or "
                                "an explicit not_applicable review."
                            ),
                        ),
                        ElectricalCheck(
                            id="pin-connectivity/connector-coverage",
                            status="NOT_CONFIGURED",
                            detail=(
                                "Required pin-connectivity scope is unavailable; declare a "
                                "required assessment or an explicit not_applicable review."
                            ),
                        ),
                    )
                )
    match contract.i2c_pullups:
        case electrical_contracts.I2cPullupAnalysis():
            assert netlist is not None
            checks.extend(i2c_pullup_checks(contract.i2c_pullups, netlist))
        case AnalysisNotApplicable(reason=reason):
            checks.append(_not_applicable_check("i2c-pullups", reason))
        case AnalysisPending():
            raise ValueError("I2C pull-up requirements remain pending")
        case None:
            pass
    match contract.can_termination:
        case electrical_contracts.CanTerminationAnalysis():
            assert netlist is not None
            checks.extend(can_termination_checks(contract.can_termination, netlist))
        case AnalysisNotApplicable(reason=reason):
            checks.append(_not_applicable_check("can-termination", reason))
        case AnalysisPending():
            raise ValueError("CAN termination requirements remain pending")
        case None:
            pass
    match contract.usb_c:
        case electrical_contracts.UsbCAnalysis():
            assert netlist is not None
            checks.extend(usb_c_checks(contract.usb_c, netlist))
        case AnalysisNotApplicable(reason=reason):
            checks.append(_not_applicable_check("usb-c", reason))
        case AnalysisPending():
            raise ValueError("USB-C requirements remain pending")
        case None:
            pass
    match contract.spi:
        case electrical_contracts.SpiAnalysis():
            assert netlist is not None
            checks.extend(spi_checks(contract.spi, netlist))
        case AnalysisNotApplicable(reason=reason):
            checks.append(_not_applicable_check("spi", reason))
        case AnalysisPending():
            raise ValueError("SPI requirements remain pending")
        case None:
            pass
    match contract.serial_peers:
        case electrical_contracts.SerialPeerAnalysis():
            assert netlist is not None
            checks.extend(serial_peer_checks(contract.serial_peers, netlist))
        case AnalysisNotApplicable(reason=reason):
            checks.append(_not_applicable_check("serial-peers", reason))
        case AnalysisPending():
            raise ValueError("Serial peer requirements remain pending")
        case None:
            pass
    return tuple(checks)


def _retained_electrical_limit_checks(
    contract: ElectricalAnalysisContract, netlist: NetlistContract | None
) -> tuple[ElectricalCheck, ...]:
    """Replay peer-voltage, rating, and device-stress limits in report order."""
    checks: list[ElectricalCheck] = []
    match contract.digital_peer_voltages:
        case electrical_contracts.DigitalPeerVoltageAnalysis():
            assert netlist is not None
            checks.extend(digital_peer_voltage_checks(contract.digital_peer_voltages, netlist))
        case AnalysisNotApplicable(reason=reason):
            checks.append(_not_applicable_check("digital-peer-voltages", reason))
        case AnalysisPending():
            raise ValueError("Digital peer voltage requirements remain pending")
        case None:
            pass
    match contract.component_voltage_ratings:
        case electrical_contracts.ComponentVoltageRatingAnalysis():
            assert netlist is not None
            checks.extend(
                component_voltage_rating_checks(contract.component_voltage_ratings, netlist)
            )
        case AnalysisNotApplicable(reason=reason):
            checks.append(_not_applicable_check("component-voltage-ratings", reason))
        case AnalysisPending():
            raise ValueError("Component voltage-rating requirements remain pending")
        case None:
            pass
    match contract.component_power_ratings:
        case electrical_contracts.ComponentPowerRatingAnalysis():
            assert netlist is not None
            checks.extend(component_power_rating_checks(contract.component_power_ratings, netlist))
        case AnalysisNotApplicable(reason=reason):
            checks.append(_not_applicable_check("component-power-ratings", reason))
        case AnalysisPending():
            raise ValueError("Component power-rating requirements remain pending")
        case None:
            pass
    match contract.connector_contact_ratings:
        case electrical_contracts.ConnectorContactRatingAnalysis():
            assert netlist is not None
            checks.extend(
                connector_contact_rating_checks(contract.connector_contact_ratings, netlist)
            )
        case AnalysisNotApplicable(reason=reason):
            checks.append(_not_applicable_check("connector-contact-ratings", reason))
        case AnalysisPending():
            raise ValueError("Connector contact rating requirements remain pending")
        case None:
            pass
    match contract.mosfet_stress:
        case electrical_contracts.MosfetStressAnalysis():
            assert netlist is not None
            checks.extend(mosfet_stress_checks(contract.mosfet_stress, netlist))
        case AnalysisNotApplicable(reason=reason):
            checks.append(_not_applicable_check("mosfet-stress", reason))
        case AnalysisPending():
            raise ValueError("MOSFET stress requirements remain pending")
        case None:
            pass
    return tuple(checks)


def _retained_rs485_checks(
    contract: ElectricalAnalysisContract, netlist: NetlistContract | None
) -> tuple[ElectricalCheck, ...]:
    checks: list[ElectricalCheck] = []
    match contract.rs485:
        case electrical_contracts.Rs485Analysis():
            assert netlist is not None
            checks.extend(rs485_checks(contract.rs485, netlist))
        case AnalysisNotApplicable(reason=reason):
            checks.append(_not_applicable_check("rs485", reason))
        case AnalysisPending():
            raise ValueError("RS-485 requirements remain pending")
        case None:
            pass
    return tuple(checks)


def _retained_control_input_checks(
    contract: ElectricalAnalysisContract, netlist: NetlistContract | None
) -> tuple[ElectricalCheck, ...]:
    checks: list[ElectricalCheck] = []
    match contract.control_inputs:
        case electrical_contracts.ControlInputsAnalysis():
            assert netlist is not None
            checks.extend(control_input_checks(contract.control_inputs, netlist))
        case AnalysisNotApplicable(reason=reason):
            checks.append(_not_applicable_check("control-inputs", reason))
        case AnalysisPending():
            raise ValueError("Control-input requirements remain pending")
        case None:
            pass
    return tuple(checks)


def _retained_power_connectivity_checks(
    root: Path,
    config: ProjectConfig,
    contract: ElectricalAnalysisContract,
    netlist: NetlistContract | None,
    netlist_sha256: Digest | None,
    project_manifest_sha256: Digest,
) -> tuple[ElectricalCheck, ...]:
    checks: list[ElectricalCheck] = []
    match contract.power_connectivity:
        case electrical_contracts.PowerConnectivityAnalysis():
            assert netlist is not None
            checks.extend(power_connectivity_checks(contract.power_connectivity, netlist))
            if contract.power_connectivity.connector_supply_scope is not None:
                checks.append(
                    source_bound_power_connectivity_connector_supply_coverage_check(
                        root,
                        config,
                        contract.power_connectivity,
                        netlist,
                        netlist_sha256=netlist_sha256,
                        project_manifest_sha256=project_manifest_sha256,
                    )
                )
        case AnalysisNotApplicable(reason=reason):
            checks.append(_not_applicable_check("power-connectivity", reason))
        case AnalysisPending():
            raise ValueError("Power connectivity requirements remain pending")
        case None:
            pass
    return tuple(checks)


def retained_post_pcb_netlist_checks(
    root: Path,
    config: ProjectConfig,
    contract: ElectricalAnalysisContract,
    netlist: NetlistContract | None,
    *,
    netlist_sha256: Digest | None,
    project_manifest_sha256: Digest,
) -> tuple[ElectricalCheck, ...]:
    """Replay netlist checks that follow the return-path stage in report order."""
    return (
        _retained_protocol_checks(
            root,
            config,
            contract,
            netlist,
            netlist_sha256,
            project_manifest_sha256,
        )
        + _retained_electrical_limit_checks(contract, netlist)
        + _retained_rs485_checks(contract, netlist)
        + _retained_control_input_checks(contract, netlist)
        + _retained_power_connectivity_checks(
            root,
            config,
            contract,
            netlist,
            netlist_sha256,
            project_manifest_sha256,
        )
    )
