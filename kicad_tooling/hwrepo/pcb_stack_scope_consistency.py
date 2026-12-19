"""Reconcile independently authored PCB scopes with the board copper stack."""

from .pcb_copper_stack_models import PcbCopperStackMap
from .pcb_protection_path_models import PcbProtectionPathMap
from .pcb_thermal_via_models import PcbThermalViaMap
from .pcb_track_width_models import PcbTrackWidthMap


def validate_thermal_stack_consistency(
    stack: PcbCopperStackMap | None, thermal: PcbThermalViaMap | None
) -> None:
    """Require every thermal-via scope to use the reviewed board stack."""
    if thermal is None:
        return
    stacks = {item.copper_stack for item in thermal.requirements}
    if len(stacks) != 1:
        raise ValueError("Thermal-via requirements disagree on the board copper stack")
    if stack is not None and stacks != {stack.copper_layers}:
        raise ValueError("Thermal-via and board copper stack declarations disagree")


def validate_track_stack_consistency(
    stack: PcbCopperStackMap | None, tracks: PcbTrackWidthMap | None
) -> None:
    """Reject track scopes targeting layers absent from the reviewed board."""
    if stack is None or tracks is None:
        return
    layers = set(stack.copper_layers)
    for rule in tracks.requirements:
        if rule.copper_layers is not None and not set(rule.copper_layers) <= layers:
            raise ValueError(f"Track-width scope {rule.id!r} uses layers outside the board stack")


def validate_protection_stack_consistency(
    stack: PcbCopperStackMap | None, protection: PcbProtectionPathMap | None
) -> None:
    """Reject protection-via scopes targeting nonexistent copper layers."""
    if stack is None or protection is None:
        return
    for rule in protection.requirements:
        if (
            rule.reference_via_layer is not None
            and rule.reference_via_layer not in stack.copper_layers
        ):
            raise ValueError(f"Protection scope {rule.id!r} uses a layer outside the board stack")
