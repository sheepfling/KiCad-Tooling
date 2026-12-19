"""Reviewed schematic identity for a mapped PCB return endpoint."""

from pydantic import Field

from .control_input_models import ControlElectricalType
from .model_primitives import Identifier, NonEmptyText, StrictModel


class PcbReturnSchematicIdentity(StrictModel):
    """Exact native symbol and part identity required for a return endpoint."""

    symbol: NonEmptyText
    part_id: Identifier
    basis: NonEmptyText
    pin_function: NonEmptyText | None = Field(default=None, exclude_if=lambda v: v is None)
    pin_electrical_type: ControlElectricalType | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
