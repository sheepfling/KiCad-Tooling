"""Shared synthetic native-evidence adapter for component power-pin gate tests."""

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
from tests.verify_design_lint_support import (
    clear_connectivity_expectations,
    connector_lint_policy,
    create_connector_lint_project,
    synthetic_native_netlist,
)
from tests.verify_support import runner_environment


def _write_synthetic_native_evidence(
    root: Path,
    output: Path,
    cli: str,
    projects: tuple[str, ...],
    observed: NetlistContract,
    preserve_contract_metadata: bool,
) -> CheckAllSummary:
    return synthetic_native_netlist(
        root,
        output,
        cli,
        projects,
        peer_pin_netlist_xml(
            observed,
            preserve_contract_metadata=preserve_contract_metadata,
        ).encode("utf-8"),
    )


def verify_component_power_pin_evidence(
    root: Path,
    observed: NetlistContract,
    *,
    preserve_contract_metadata: bool = False,
) -> ProjectVerificationReport:
    """Run native-depth verify using tooling-owned synthetic typed evidence."""

    def run_native(project_root: Path, request: NativeProjectCheckRequest) -> CheckAllSummary:
        return _write_synthetic_native_evidence(
            project_root,
            request.output,
            request.cli,
            request.project_ids or (),
            observed,
            preserve_contract_metadata,
        )

    with (
        runner_environment("10.0.0"),
        patch(
            "kicad_tooling.hwrepo.project_verification.run_native_project_check",
            side_effect=run_native,
        ),
    ):
        return verify(root, "controller", depth="native", runner="local")


def _synthetic_component_power_pin_validation(
    root: Path,
    request: NativeProjectValidationRequest,
    observed: NetlistContract,
    preserve_contract_metadata: bool,
) -> ValidationSummary:
    _write_synthetic_native_evidence(
        root,
        request.output.parent,
        request.cli,
        ("controller",),
        observed,
        preserve_contract_metadata,
    )
    return read_model(request.output / "summary.json", ValidationSummary)


def check_all_component_power_pin_evidence(
    root: Path,
    output_name: str,
    observed: NetlistContract,
    *,
    preserve_contract_metadata: bool = False,
) -> CheckAllSummary:
    """Run check-all with the same deterministic synthetic native evidence."""
    with patch(
        "kicad_tooling.hwrepo.native_project_check.validate_project",
        side_effect=lambda project_root, request: _synthetic_component_power_pin_validation(
            project_root,
            request,
            observed,
            preserve_contract_metadata,
        ),
    ):
        return check_all(
            root,
            root / "build" / output_name,
            "synthetic-kicad-cli",
            ["controller"],
        )


def create_component_power_pin_lint_project(path: Path) -> Path:
    """Create a public-template checkout with component pin contracts cleared."""
    root = create_connector_lint_project(path)
    clear_connectivity_expectations(root, design_lint=connector_lint_policy())
    return root


__all__ = [
    "check_all_component_power_pin_evidence",
    "create_component_power_pin_lint_project",
    "verify_component_power_pin_evidence",
]
