"""Retained role assignments for mapped regulator feedback calculations."""

from pydantic import model_validator

from .model_primitives import Reference, StrictModel
from .native_pin_identity import is_native_pin_reference, native_pin_key


class RegulatorFeedbackPins(StrictModel):
    """Exact component pins in the conventional feedback topology."""

    output: Reference
    feedback: Reference
    upper_rail: Reference
    upper_feedback: Reference
    lower_feedback: Reference
    lower_reference: Reference

    @model_validator(mode="after")
    def distinct(self) -> "RegulatorFeedbackPins":
        pins = tuple(self.model_dump().values())
        if (
            any(not is_native_pin_reference(pin) for pin in pins)
            or len({native_pin_key(pin) for pin in pins}) != 6
        ):
            raise ValueError("Regulator feedback roles require distinct pins")
        return self


def retained_regulator_topology_matches(
    pins: RegulatorFeedbackPins,
    assignments: dict[str, tuple[str, ...]],
    regulator: str,
    order: tuple[str, str],
    output_net: str,
    reference_net: str,
    feedback_net: str | None,
) -> bool:
    """Verify role ownership and the three distinct observed nets."""
    if (
        feedback_net is None
        or len({net.casefold() for net in (output_net, reference_net, feedback_net)}) != 3
    ):
        return False
    expected = (
        (pins.output, regulator, output_net),
        (pins.feedback, regulator, feedback_net),
        (pins.upper_rail, order[0], output_net),
        (pins.upper_feedback, order[0], feedback_net),
        (pins.lower_feedback, order[1], feedback_net),
        (pins.lower_reference, order[1], reference_net),
    )
    return all(
        is_native_pin_reference(pin)
        and native_pin_key(pin)[0] == reference.casefold()
        and assignments.get(pin) == (net,)
        for pin, reference, net in expected
    )
