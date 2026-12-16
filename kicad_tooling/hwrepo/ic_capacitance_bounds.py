"""Reviewed lower retention bounds for an exact decoupling capacitor."""

from typing import Annotated

from pydantic import Field

from .model_primitives import NonEmptyText, StrictModel

RetentionFactor = Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)]


class IcCapacitanceBounds(StrictModel):
    """Independent conservative factors for a stated operating envelope."""

    tolerance_fraction: RetentionFactor
    bias_fraction: RetentionFactor
    temperature_fraction: RetentionFactor
    basis: NonEmptyText
