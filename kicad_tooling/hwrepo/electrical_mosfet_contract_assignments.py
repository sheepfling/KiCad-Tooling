"""Extract reviewed MOSFET terminal net assignments."""

from .authored_pin_net_assignment import AuthoredPinNetAssignment
from .mosfet_stress_models import MosfetStressAnalysis


def mosfet_authored_pin_net_assignments(
    analysis: MosfetStressAnalysis,
) -> tuple[AuthoredPinNetAssignment, ...]:
    """Return the exact drain, gate and source mappings for each device."""
    return tuple(
        AuthoredPinNetAssignment(
            pin=pin, net=net, source=f"MOSFET stress {role} map {requirement.id!r}"
        )
        for requirement in analysis.requirements
        for role, pin, net in (
            ("drain", requirement.drain_pin, requirement.drain_net),
            ("gate", requirement.gate_pin, requirement.gate_net),
            ("source", requirement.source_pin, requirement.source_net),
        )
    )
