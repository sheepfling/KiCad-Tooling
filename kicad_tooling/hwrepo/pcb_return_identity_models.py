"""Reviewed schematic identity for a mapped PCB return endpoint."""

from .model_primitives import Identifier, NonEmptyText, StrictModel


class PcbReturnSchematicIdentity(StrictModel):
    """Exact native symbol and part identity required for a return endpoint."""

    symbol: NonEmptyText
    part_id: Identifier
    basis: NonEmptyText
