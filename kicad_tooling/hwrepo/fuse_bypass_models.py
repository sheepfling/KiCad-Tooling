"""Reviewed limits for resistive bypass discovery around a fuse."""

from typing import Annotated

from pydantic import Field

from .resistor_bypass_models import ResistorBypassScreen


class FuseBypassScreen(ResistorBypassScreen):
    """Bound fitted resistor paths around a mapped fuse."""

    maximum_resistance_ohm: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
