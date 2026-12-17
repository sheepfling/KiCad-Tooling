"""Recognize bounded schematic evidence of split CAN termination."""

from .netlist_contract_models import NetlistContract
from .resistor_chain_paths import ResistorChainPath
from .split_resistor_termination import split_resistor_termination_paths


def split_can_termination_paths(
    observed: NetlistContract, high: str, low: str
) -> tuple[ResistorChainPath, ...]:
    """Return split paths without imposing a CAN resistance range."""
    return split_resistor_termination_paths(observed, high, low)


def has_split_can_termination(observed: NetlistContract, high: str, low: str) -> bool:
    """Recognize a two-leg path totaling 108–132 ohms."""
    return any(
        path.resistance is not None and 108 <= path.resistance <= 132
        for path in split_can_termination_paths(observed, high, low)
    )
