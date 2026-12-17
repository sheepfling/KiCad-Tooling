"""Fuse bypass views of the shared bounded resistor-chain analysis."""

from .netlist_contract_models import NetlistContract
from .resistor_chain_paths import ResistorChainPath, resistor_chain_paths


def fuse_bypass_paths(
    observed: NetlistContract, nets: tuple[str, str], max_parts: int, max_ohms: float
) -> tuple[ResistorChainPath, ...]:
    return resistor_chain_paths(observed, nets, max_parts, max_ohms)


def unknown_resistive_bypass_paths(
    observed: NetlistContract, nets: tuple[str, str], max_parts: int, max_ohms: float
) -> tuple[tuple[str, ...], ...]:
    return tuple(
        path.references
        for path in fuse_bypass_paths(observed, nets, max_parts, max_ohms)
        if path.resistance is None
    )
