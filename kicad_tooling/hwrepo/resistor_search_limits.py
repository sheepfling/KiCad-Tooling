"""Shared work budget for optional bounded resistor graph searches."""

from dataclasses import dataclass

MAX_RESISTOR_SEARCH_STEPS = 100_000


class ResistorSearchLimitExceeded(ValueError):
    """The bounded search could not establish complete coverage."""


@dataclass(slots=True)
class ResistorSearchBudget:
    remaining: int

    def consume(self) -> None:
        if self.remaining <= 0:
            raise ResistorSearchLimitExceeded("Resistor graph search exceeded its work budget")
        self.remaining -= 1
