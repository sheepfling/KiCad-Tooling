"""Synthetic native evidence for component-peer verification gates."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from kicad_tooling.check_all import check_all
from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.models import (
    CheckAllSummary,
    ValidationSummary,
)
from kicad_tooling.hwrepo.native_project_check_models import NativeProjectCheckRequest
from kicad_tooling.hwrepo.native_project_validation_models import NativeProjectValidationRequest
from kicad_tooling.verify import verify
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.component_peer_power_input_support import (
    generic_peer_power_input_netlist,
    named_peer_power_input_netlist,
)
from tests.verify_design_lint_support import (
    clear_connectivity_expectations,
    connector_lint_policy,
    create_connector_lint_project,
    synthetic_native_netlist,
)
from tests.verify_support import runner_environment


def synthetic_component_peer_native(
    root: Path,
    output: Path,
    cli: str,
    projects: tuple[str, ...],
    *,
    fault: bool,
    named: bool = False,
) -> CheckAllSummary:
    """Write a source-bound synthetic netlist for one peer-pin gate case."""
    if named:
        builder = named_peer_power_input_netlist
        assignments = ("SYNTHETIC_RAIL_A", None) if fault else ("+3V3", "+3V3")
    else:
        builder = generic_peer_power_input_netlist
        assignments = ("SYNTHETIC_RAIL_A", "SYNTHETIC_RAIL_B") if fault else ("+3V3", "+3V3")
    observed = builder(assignments=assignments)
    return synthetic_native_netlist(
        root,
        output,
        cli,
        projects,
        peer_pin_netlist_xml(observed).encode("utf-8"),
    )


def _synthetic_component_peer_validation(
    root: Path,
    request: NativeProjectValidationRequest,
    *,
    fault: bool,
    named: bool = False,
) -> ValidationSummary:
    synthetic_component_peer_native(
        root,
        request.output.parent,
        request.cli,
        ("controller",),
        fault=fault,
        named=named,
    )
    return read_model(request.output / "summary.json", ValidationSummary)


def verify_component_peer_evidence(root: Path, *, fault: bool, named: bool = False):
    """Run native-depth verify with deterministic component peer evidence."""

    def run_native(project_root: Path, request: NativeProjectCheckRequest) -> CheckAllSummary:
        return synthetic_component_peer_native(
            project_root,
            request.output,
            request.cli,
            request.project_ids or (),
            fault=fault,
            named=named,
        )

    with (
        runner_environment("10.0.0"),
        patch(
            "kicad_tooling.hwrepo.project_verification.run_native_project_check",
            side_effect=run_native,
        ),
    ):
        return verify(root, "controller", depth="native", runner="local")


def check_ci_with_component_peer_evidence(
    root: Path, output_name: str, *, fault: bool, named: bool = False
):
    """Run check-all with deterministic component peer native evidence."""
    with patch(
        "kicad_tooling.hwrepo.native_project_check.validate_project",
        side_effect=lambda project_root, request: _synthetic_component_peer_validation(
            project_root,
            request,
            fault=fault,
            named=named,
        ),
    ):
        return check_all(
            root,
            root / "build" / output_name,
            "synthetic-kicad-cli",
            ["controller"],
        )


def create_component_peer_lint_project(path: Path) -> Path:
    """Create a disposable public template checkout without connectivity expectations."""
    root = create_connector_lint_project(path)
    clear_connectivity_expectations(root, design_lint=connector_lint_policy())
    return root


__all__ = [
    "check_ci_with_component_peer_evidence",
    "create_component_peer_lint_project",
    "verify_component_peer_evidence",
]
