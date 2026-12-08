"""Project-authored USB-C pin assignments for electrical contract checks."""

from __future__ import annotations

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending

from .electrical_contract_consistency import AuthoredPinNetAssignment
from .usb_c_models import (
    UsbCAnalysis,
    UsbCcControllerAttachment,
    UsbCProtectionAnalysis,
    UsbCVbusCapacitanceRequirement,
)


def usb_c_authored_pin_net_assignments(
    analysis: UsbCAnalysis | AnalysisNotApplicable | AnalysisPending | None,
) -> tuple[AuthoredPinNetAssignment, ...]:
    """Project exact USB-C port and mapped component pins into common consistency rows."""
    if not isinstance(analysis, UsbCAnalysis):
        return ()

    rows: list[AuthoredPinNetAssignment] = []
    for port in analysis.ports:
        for role, line in (("CC1", port.cc1), ("CC2", port.cc2)):
            rows.append(
                AuthoredPinNetAssignment(
                    pin=line.connector_pin,
                    net=line.net,
                    source=f"USB-C port {port.id!r} {role} connector pin map",
                )
            )
            if isinstance(line.attachment, UsbCcControllerAttachment):
                rows.append(
                    AuthoredPinNetAssignment(
                        pin=line.attachment.controller_pin,
                        net=line.net,
                        source=f"USB-C port {port.id!r} {role} controller pin map",
                    )
                )

        for item in port.vbus_pins:
            rows.append(
                AuthoredPinNetAssignment(
                    pin=item.pin,
                    net=item.net,
                    source=f"USB-C port {port.id!r} VBUS pin map",
                )
            )
        for pin in port.ground_pins:
            rows.append(
                AuthoredPinNetAssignment(
                    pin=pin,
                    net=port.ground_net,
                    source=f"USB-C port {port.id!r} ground pin map",
                )
            )

        if port.vbus_path is not None:
            for element in port.vbus_path.elements:
                for item in element.pin_assignments:
                    rows.append(
                        AuthoredPinNetAssignment(
                            pin=item.pin,
                            net=item.net,
                            source=(
                                f"USB-C VBUS path {port.vbus_path.id!r} component "
                                f"{element.reference!r} pin map"
                            ),
                        )
                    )

        if isinstance(port.protection, UsbCProtectionAnalysis):
            for component in port.protection.components:
                for item in component.pins:
                    rows.append(
                        AuthoredPinNetAssignment(
                            pin=item.pin,
                            net=item.net,
                            source=f"USB-C protection component {component.reference!r} pin map",
                        )
                    )

        if isinstance(port.vbus_capacitance, UsbCVbusCapacitanceRequirement):
            for capacitor in port.vbus_capacitance.capacitors:
                for item in capacitor.pins:
                    rows.append(
                        AuthoredPinNetAssignment(
                            pin=item.pin,
                            net=item.net,
                            source=f"USB-C VBUS capacitor {capacitor.reference!r} pin map",
                        )
                    )

    return tuple(rows)
