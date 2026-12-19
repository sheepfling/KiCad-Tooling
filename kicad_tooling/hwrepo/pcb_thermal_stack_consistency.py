"""Reconcile independently authored board and thermal-via copper stacks."""

from .pcb_copper_stack_models import PcbCopperStackMap
from .pcb_thermal_via_models import PcbThermalViaMap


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
