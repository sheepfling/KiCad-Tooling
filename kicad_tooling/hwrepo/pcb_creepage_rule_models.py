"""Project-authored board-wide native creepage rule requirement."""

from typing import Literal

from .model_primitives import NonEmptyText, PositiveCount, StrictModel


class PcbCreepageRuleMap(StrictModel):
    """Minimum creepage to be enforced by a named unconditional native rule."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    rule_name: NonEmptyText
    minimum_creepage_nm: PositiveCount
