"""Project-authored end-to-end startup deadlines for ordered dependency paths."""

from typing import Annotated

from pydantic import Field

from .model_primitives import Identifier, NonEmptyText, StrictModel
from .power_sequence_timing_models import Milliseconds


class PowerSequencePathDeadline(StrictModel):
    """Latest final enable relative to the first stage's enable assertion."""

    id: Identifier
    dependency_ids: Annotated[tuple[Identifier, ...], Field(min_length=2)]
    latest_enable_ms: Milliseconds
    basis: NonEmptyText
