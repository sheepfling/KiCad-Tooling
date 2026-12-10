"""Source-bound native evidence for schematic geometry regressions."""

from __future__ import annotations

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.models import NetlistContract
from kicad_tooling.hwrepo.schematic_geometry import SchematicGeometryScan
from tests.design_lint_fixtures import coach


def coach_for_schematic_scan(
    netlist: NetlistContract,
    scan: SchematicGeometryScan,
    *,
    project_id: str,
) -> ContractCoachReport:
    """Bind synthetic native evidence to every source represented by a scan."""
    source_hashes = {binding.source_path: binding.source_sha256 for binding in scan.source_bindings}
    return coach(netlist).model_copy(
        update={"project_id": project_id, "source_hashes": source_hashes}
    )
