"""Build source-hashed power-symbol context for hosted native fixtures."""

from __future__ import annotations

from pathlib import Path

from .hwrepo.contract_coach_models import ContractCoachReport
from .hwrepo.design_lint_component_coverage import ComponentMapCoverageInputs
from .hwrepo.design_lint_evaluation_types import DesignLintEvaluationRequest
from .hwrepo.design_lint_policy_models import DesignLintPolicy
from .hwrepo.evidence import digest, digest_bytes
from .hwrepo.schematic_geometry_models import SchematicSourceFile, VerifiedSchematicSourceTree
from .hwrepo.schematic_power_symbol_models import SchematicPowerSymbolNames
from .hwrepo.schematic_power_symbols import schematic_power_symbol_names


def source_bound_power_symbol_context(
    *,
    source: Path,
    source_path: str,
    project_directory: str,
    netlist_path: Path,
    netlist_sha256: str,
    expected_source_sha256: str,
) -> SchematicPowerSymbolNames:
    """Extract global power names only from the hashed schematic and netlist."""
    contents = source.read_bytes()
    source_sha256 = digest_bytes(contents)
    if source_sha256 != expected_source_sha256:
        raise ValueError("Contextual power-symbol fixture source changed during evaluation")
    if digest(netlist_path) != netlist_sha256:
        raise ValueError("Contextual power-symbol fixture requires the current netlist digest")

    source_file = SchematicSourceFile(
        source_path=source_path,
        source_sha256=source_sha256,
        contents=contents,
    )
    source_tree = VerifiedSchematicSourceTree(
        root_path=source_path,
        project_directory=project_directory,
        source_files=(source_file,),
    )
    return schematic_power_symbol_names(source_tree, netlist_sha256=netlist_sha256)


def source_bound_power_symbol_evaluation_request(
    project_id: str,
    coach: ContractCoachReport,
    source: Path,
    netlist_path: Path,
    *,
    fixture_directory: str,
    expected_source_sha256: str,
) -> DesignLintEvaluationRequest:
    """Build the shared evaluation request for a COM-context native fixture."""
    if coach.netlist_sha256 is None:
        raise ValueError("Contextual power-symbol fixture requires the current netlist digest")
    fixture_path = f"tests/fixtures/design_lint/{fixture_directory}/{source.name}"
    context = source_bound_power_symbol_context(
        source=source,
        source_path=fixture_path,
        project_directory=f"tests/fixtures/design_lint/{fixture_directory}",
        netlist_path=netlist_path,
        netlist_sha256=coach.netlist_sha256,
        expected_source_sha256=expected_source_sha256,
    )
    return DesignLintEvaluationRequest(
        project_id=project_id,
        coach=coach,
        policy=DesignLintPolicy(),
        component_map_coverage=ComponentMapCoverageInputs(),
        schematic_power_symbols=context,
    )
