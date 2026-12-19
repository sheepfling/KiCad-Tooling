"""Replay retained protocol contracts against the bound native netlist."""

from . import electrical_analysis_contract_models as electrical_contracts
from .can_termination_contract import can_termination_checks
from .electrical_report_models import ElectricalCheck
from .i2c_pullup_contract import i2c_pullup_checks
from .netlist_contract_models import NetlistContract
from .serial_heuristics import serial_peer_checks
from .spi_contract import spi_checks
from .usb_c_contract import usb_c_checks


def retained_protocol_checks(
    netlist: NetlistContract | None,
    i2c_pullups: electrical_contracts.I2cPullupAnalysis
    | electrical_contracts.AnalysisNotApplicable
    | electrical_contracts.AnalysisPending
    | None,
    can_termination: electrical_contracts.CanTerminationAnalysis
    | electrical_contracts.AnalysisNotApplicable
    | electrical_contracts.AnalysisPending
    | None,
    usb_c: electrical_contracts.UsbCAnalysis
    | electrical_contracts.AnalysisNotApplicable
    | electrical_contracts.AnalysisPending
    | None,
    spi: electrical_contracts.SpiAnalysis
    | electrical_contracts.AnalysisNotApplicable
    | electrical_contracts.AnalysisPending
    | None,
    serial_peers: electrical_contracts.SerialPeerAnalysis
    | electrical_contracts.AnalysisNotApplicable
    | electrical_contracts.AnalysisPending
    | None,
) -> tuple[ElectricalCheck, ...]:
    checks: list[ElectricalCheck] = []
    if isinstance(i2c_pullups, electrical_contracts.I2cPullupAnalysis):
        assert netlist is not None
        checks.extend(i2c_pullup_checks(i2c_pullups, netlist))
    elif i2c_pullups is not None:
        if not isinstance(i2c_pullups, electrical_contracts.AnalysisNotApplicable):
            raise ValueError("I2C pull-up requirements remain pending")  # noqa: TRY004 - incomplete policy
        checks.append(
            ElectricalCheck(
                id="i2c-pullups",
                status="NOT_APPLICABLE",
                detail=i2c_pullups.reason,
            )
        )
    if isinstance(can_termination, electrical_contracts.CanTerminationAnalysis):
        assert netlist is not None
        checks.extend(can_termination_checks(can_termination, netlist))
    elif can_termination is not None:
        if not isinstance(can_termination, electrical_contracts.AnalysisNotApplicable):
            raise ValueError("CAN termination requirements remain pending")  # noqa: TRY004 - incomplete policy
        checks.append(
            ElectricalCheck(
                id="can-termination",
                status="NOT_APPLICABLE",
                detail=can_termination.reason,
            )
        )
    if isinstance(usb_c, electrical_contracts.UsbCAnalysis):
        assert netlist is not None
        checks.extend(usb_c_checks(usb_c, netlist))
    elif usb_c is not None:
        if not isinstance(usb_c, electrical_contracts.AnalysisNotApplicable):
            raise ValueError("USB-C requirements remain pending")  # noqa: TRY004 - incomplete policy
        checks.append(ElectricalCheck(id="usb-c", status="NOT_APPLICABLE", detail=usb_c.reason))
    if isinstance(spi, electrical_contracts.SpiAnalysis):
        assert netlist is not None
        checks.extend(spi_checks(spi, netlist))
    elif spi is not None:
        if not isinstance(spi, electrical_contracts.AnalysisNotApplicable):
            raise ValueError("SPI requirements remain pending")  # noqa: TRY004 - incomplete policy
        checks.append(ElectricalCheck(id="spi", status="NOT_APPLICABLE", detail=spi.reason))
    if isinstance(serial_peers, electrical_contracts.SerialPeerAnalysis):
        assert netlist is not None
        checks.extend(serial_peer_checks(serial_peers, netlist))
    elif serial_peers is not None:
        if not isinstance(serial_peers, electrical_contracts.AnalysisNotApplicable):
            raise ValueError("Serial peer requirements remain pending")  # noqa: TRY004 - incomplete policy
        checks.append(
            ElectricalCheck(
                id="serial-peers",
                status="NOT_APPLICABLE",
                detail=serial_peers.reason,
            )
        )
    return tuple(checks)
