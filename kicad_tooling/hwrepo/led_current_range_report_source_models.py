"""Typed saved-report source for mapped LED current-window evaluation."""

from __future__ import annotations

from typing import Annotated

from pydantic import Field, model_validator

from .led_current_models import LedCurrentMap
from .led_current_range import led_current_map_sha256
from .model_primitives import Digest, NonNegativeCount, StrictModel
from .netlist_contract_models import NetlistContract


class LedCurrentRangeCandidateReportSourceScan(StrictModel):
    """Exact authored map and normalized netlist routed through the LED rule."""

    led_map: LedCurrentMap
    observed_netlist: NetlistContract | None
    map_sha256: Digest
    netlist_sha256: Digest | None
    requirement_count: Annotated[NonNegativeCount, Field(gt=0)]

    @model_validator(mode="after")
    def source_identity_matches_map(self) -> LedCurrentRangeCandidateReportSourceScan:
        if led_current_map_sha256(self.led_map) != self.map_sha256:
            raise ValueError("LED current source map must match its retained digest")
        if self.requirement_count != len(self.led_map.leds):
            raise ValueError("LED current source scope must match authored requirements")
        return self
