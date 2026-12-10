"""Typed saved-report inputs for mapped USB data-path evaluation."""

from __future__ import annotations

from typing import Annotated

from pydantic import Field, model_validator

from .model_primitives import Digest, NonNegativeCount, StrictModel
from .netlist_contract_models import NetlistContract
from .usb_data_path_models import UsbDataPathMap, usb_data_path_map_sha256


class UsbDataPathCandidateReportSourceScan(StrictModel):
    """Exact authored USB map and normalized netlist used by the live evaluator."""

    authored_map: UsbDataPathMap
    observed_netlist: NetlistContract | None
    map_sha256: Digest
    netlist_sha256: Digest | None
    requirement_count: Annotated[NonNegativeCount, Field(gt=0)]

    @model_validator(mode="after")
    def source_identity_matches_map(self) -> UsbDataPathCandidateReportSourceScan:
        if usb_data_path_map_sha256(self.authored_map) != self.map_sha256:
            raise ValueError("USB data-path source map must match its retained digest")
        requirement_count = len(self.authored_map.interfaces) + len(
            self.authored_map.superspeed_interfaces
        )
        if self.requirement_count != requirement_count:
            raise ValueError("USB data-path source scope must match authored requirements")
        return self
