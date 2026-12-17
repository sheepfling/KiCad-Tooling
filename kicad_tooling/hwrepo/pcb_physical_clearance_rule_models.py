"""Project-authored board-wide native physical_clearance rule requirement."""

from typing import Literal

from .model_primitives import NonEmptyText, PositiveCount, StrictModel


class PcbPhysicalClearanceRuleMap(StrictModel):
    """Minimum physical_clearance to be enforced by a named unconditional native rule."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    rule_name: NonEmptyText
    minimum_clearance_nm: PositiveCount
