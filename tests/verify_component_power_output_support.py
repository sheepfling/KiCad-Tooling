"""Source-bound synthetic evidence for component power-output gates."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from kicad_tooling.check_all import check_all
from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.models import NetlistContract, ValidationSummary
from kicad_tooling.hwrepo.native_project_check_models import (
    CheckAllSummary,
    NativeProjectCheckRequest,
)
from kicad_tooling.hwrepo.native_project_validation_models import NativeProjectValidationRequest
from kicad_tooling.hwrepo.project_verification_report_models import ProjectVerificationReport
from kicad_tooling.verify import verify
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.design_lint_fixtures.power import generic_component_power_output_netlist
from tests.verify_design_lint_support import (
    clear_connectivity_expectations,
    connector_lint_policy,
    create_connector_lint_project,
    synthetic_native_netlist,
)
from tests.verify_support import runner_environment


def _component_power_output_netlist(*, connected: bool) -> NetlistContract:
    return generic_component_power_output_netlist(
        connected=connected,
        function="1",
        electrical_type="power_out",
    )


def _write_synthetic_native_evidence(
    root: Path,
    output: Path,
    cli: str,
    projects: tuple[str, ...],
    *,
    connected: bool,
) -> CheckAllSummary:
    return synthetic_native_netlist(
        root,
        output,
        cli,
        projects,
        peer_pin_netlist_xml(_component_power_output_netlist(connected=connected)).encode("utf-8"),
    )


def verify_component_power_output_evidence(
    root: Path,
    *,
    connected: bool,
) -> ProjectVerificationReport:
    """Run native-depth verify with synthetic power-output netlist evidence."""

    def run_native(project_root: Path, request: NativeProjectCheckRequest) -> CheckAllSummary:
        return _write_synthetic_native_evidence(
            project_root,
            request.output,
            request.cli,
            request.project_ids or (),
            connected=connected,
        )

    with (
        runner_environment("10.0.0"),
        patch(
            "kicad_tooling.hwrepo.project_verification.run_native_project_check",
            side_effect=run_native,
        ),
    ):
        return verify(root, "controller", depth="native", runner="local")


def _synthetic_component_power_output_validation(
    root: Path,
    request: NativeProjectValidationRequest,
    *,
    connected: bool,
) -> ValidationSummary:
    _write_synthetic_native_evidence(
        root,
        request.output.parent,
        request.cli,
        ("controller",),
        connected=connected,
    )
    return read_model(request.output / "summary.json", ValidationSummary)


def check_all_component_power_output_evidence(
    root: Path,
    output_name: str,
    *,
    connected: bool,
) -> CheckAllSummary:
    """Run check-all with the same deterministic synthetic netlist evidence."""
    with patch(
        "kicad_tooling.hwrepo.native_project_check.validate_project",
        side_effect=lambda project_root, request: _synthetic_component_power_output_validation(
            project_root,
            request,
            connected=connected,
        ),
    ):
        return check_all(
            root,
            root / "build" / output_name,
            "synthetic-kicad-cli",
            ["controller"],
        )


def create_component_power_output_lint_project(path: Path) -> Path:
    """Create a public-template checkout with pin/net requirements cleared."""
    root = create_connector_lint_project(path)
    clear_connectivity_expectations(root, design_lint=connector_lint_policy())
    return root


__all__ = [
    "check_all_component_power_output_evidence",
    "create_component_power_output_lint_project",
    "verify_component_power_output_evidence",
]
