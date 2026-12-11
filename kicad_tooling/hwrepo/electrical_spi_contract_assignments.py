"""Project-authored SPI pin assignments for electrical contract checks."""

from __future__ import annotations

from collections.abc import MutableSequence

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending

from .electrical_contract_consistency import AuthoredPinNetAssignment
from .spi_models import SpiAnalysis, SpiMisoConnectedRequirement


def spi_authored_pin_net_assignments(
    analysis: SpiAnalysis | AnalysisNotApplicable | AnalysisPending | None,
) -> tuple[AuthoredPinNetAssignment, ...]:
    """Project declared SPI controller, device, bridge, and bias pins into rows."""
    if not isinstance(analysis, SpiAnalysis):
        return ()

    rows: list[AuthoredPinNetAssignment] = []
    for bus in analysis.buses:
        controller = bus.controller
        _append_assignment(
            rows,
            controller.sck.pin,
            controller.sck.net,
            f"SPI bus {bus.id!r} controller SCK pin map",
        )
        _append_assignment(
            rows,
            controller.mosi.pin,
            controller.mosi.net,
            f"SPI bus {bus.id!r} controller MOSI pin map",
        )
        if isinstance(controller.miso, SpiMisoConnectedRequirement):
            _append_assignment(
                rows,
                controller.miso.pin,
                controller.miso.net,
                f"SPI bus {bus.id!r} controller MISO pin map",
            )
        for select in controller.chip_selects:
            _append_assignment(
                rows, select.pin, select.net, f"SPI bus {bus.id!r} controller chip-select pin map"
            )

        for device in bus.devices:
            for role, pin_map in (("SCK", device.sck), ("MOSI", device.mosi)):
                _append_assignment(
                    rows,
                    pin_map.pin,
                    pin_map.net,
                    f"SPI bus {bus.id!r} device {device.id!r} {role} pin map",
                )
            if isinstance(device.miso, SpiMisoConnectedRequirement):
                _append_assignment(
                    rows,
                    device.miso.pin,
                    device.miso.net,
                    f"SPI bus {bus.id!r} device {device.id!r} MISO pin map",
                )
            _append_assignment(
                rows,
                device.chip_select.pin,
                device.chip_select.net,
                f"SPI bus {bus.id!r} device {device.id!r} chip-select pin map",
            )

        for bridge in bus.bridges:
            for path in bridge.paths:
                _append_assignment(
                    rows,
                    path.from_pin,
                    path.from_net,
                    f"SPI bus {bus.id!r} bridge {bridge.reference!r} {path.signal} from pin map",
                )
                _append_assignment(
                    rows,
                    path.to_pin,
                    path.to_net,
                    f"SPI bus {bus.id!r} bridge {bridge.reference!r} {path.signal} to pin map",
                )

    for array in analysis.chip_select_pullup_arrays:
        for channel in array.channels:
            _append_assignment(
                rows,
                channel.signal_pin,
                channel.signal_net,
                f"SPI chip-select bias array {array.reference!r} channel {channel.id!r} signal pin map",
            )
            _append_assignment(
                rows,
                channel.rail_pin,
                channel.rail_net,
                f"SPI chip-select bias array {array.reference!r} channel {channel.id!r} rail pin map",
            )

    return tuple(rows)


def _append_assignment(
    rows: MutableSequence[AuthoredPinNetAssignment], pin: str, net: str, source: str
) -> None:
    rows.append(AuthoredPinNetAssignment(pin=pin, net=net, source=source))
