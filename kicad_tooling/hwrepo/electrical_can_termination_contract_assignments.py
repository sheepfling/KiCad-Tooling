"""Project-authored CAN pin assignments for electrical contract checks."""

from __future__ import annotations

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending

from .can_termination_models import CanTerminationAnalysis
from .electrical_contract_consistency import AuthoredPinNetAssignment


def can_termination_authored_pin_net_assignments(
    analysis: CanTerminationAnalysis | AnalysisNotApplicable | AnalysisPending | None,
) -> tuple[AuthoredPinNetAssignment, ...]:
    """Project exact CAN bus and mapped termination pins into consistency rows."""
    if not isinstance(analysis, CanTerminationAnalysis):
        return ()

    rows: list[AuthoredPinNetAssignment] = []
    for bus in analysis.buses:
        for role, pins, net in (
            ("high", bus.high_pins, bus.high_net),
            ("low", bus.low_pins, bus.low_net),
        ):
            for pin in pins:
                rows.append(
                    AuthoredPinNetAssignment(
                        pin=pin,
                        net=net,
                        source=f"CAN termination bus {bus.id!r} {role} pin map",
                    )
                )

        for endpoint in bus.endpoints:
            for array in endpoint.resistor_arrays:
                for channel in array.channels:
                    for pin, net in (
                        (channel.first_pin, channel.first_net),
                        (channel.second_pin, channel.second_net),
                    ):
                        rows.append(
                            AuthoredPinNetAssignment(
                                pin=pin,
                                net=net,
                                source=(
                                    f"CAN termination resistor array {array.reference!r} "
                                    f"endpoint {endpoint.id!r} channel {channel.id!r} pin map"
                                ),
                            )
                        )

            capacitor = endpoint.midpoint_capacitor
            if capacitor is not None and endpoint.midpoint_net is not None:
                for role, pin, net in (
                    ("midpoint", capacitor.midpoint_pin, endpoint.midpoint_net),
                    ("reference", capacitor.reference_pin, capacitor.reference_net),
                ):
                    rows.append(
                        AuthoredPinNetAssignment(
                            pin=pin,
                            net=net,
                            source=(
                                f"CAN termination midpoint capacitor {capacitor.reference!r} "
                                f"{role} pin map"
                            ),
                        )
                    )

    return tuple(rows)
