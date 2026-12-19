"""Validate authored via kinds and spans against a native copper stack."""

from typing import Literal


def validate_via_span(
    kind: Literal["through", "blind", "buried", "micro"],
    start_layer: str,
    end_layer: str,
    stack: tuple[str, ...],
) -> None:
    """Reject spans incompatible with the observed copper stack."""
    if start_layer not in stack or end_layer not in stack or start_layer == end_layer:
        raise ValueError("Via span is absent from the native copper stack or degenerate")
    first, last = sorted((stack.index(start_layer), stack.index(end_layer)))
    outer_count = int(first == 0) + int(last == len(stack) - 1)
    expected = {"through": 2, "blind": 1, "buried": 0}
    if kind in expected and outer_count != expected[kind]:
        raise ValueError("Via span kind conflicts with the native copper span")
    if kind == "micro" and last - first != 1:
        raise ValueError("Microvia span must use adjacent copper layers")
