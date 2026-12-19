"""Preserve passive pin-to-net associations in order-independent finding evidence."""


def passive_terminal_assignments(pins: tuple[str, str], nets: tuple[str, str]) -> tuple[str, str]:
    """Project native terminal order into explicit pin-to-net associations."""
    return (f"{pins[0]}={nets[0]}", f"{pins[1]}={nets[1]}")
