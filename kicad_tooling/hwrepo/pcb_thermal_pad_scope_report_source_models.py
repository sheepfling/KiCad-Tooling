"""Project-kind and authored-map context for saved thermal-pad scope replay."""

from __future__ import annotations

from pydantic import model_validator

from .model_primitives import Digest, StrictModel
from .pcb_thermal_via_models import PcbThermalViaMap, pcb_thermal_via_map_sha256
from .project_models import ProjectKind


class PcbThermalPadScopeReportSourceScan(StrictModel):
    """Retain project scope and the exact authored map beside the shared netlist scan."""

    project_kind: ProjectKind | None
    project_manifest_sha256: Digest | None
    thermal_via_map: PcbThermalViaMap | None
    thermal_via_map_sha256: Digest | None

    @model_validator(mode="after")
    def map_digest_matches_retained_map(self) -> PcbThermalPadScopeReportSourceScan:
        if self.thermal_via_map_sha256 != pcb_thermal_via_map_sha256(self.thermal_via_map):
            raise ValueError("Thermal-pad scope source map digest must match the retained map")
        return self
