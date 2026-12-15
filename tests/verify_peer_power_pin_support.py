"""Synthetic native evidence for peer power-pin verification gates."""

from __future__ import annotations

from pathlib import Path
from typing import Literal
from unittest.mock import patch

from kicad_tooling.check_all import check_all
from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.models import (
    CheckAllSummary,
    NetlistContract,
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
from tests.connector_footprint_peer_support import (
    named_power_input_all_open_netlist,
    named_power_input_divergence_netlist,
    named_power_output_all_open_netlist,
)
from tests.design_lint_fixtures.connector_named_power_aliases import (
    named_connector_power_alias_netlist,
)
from tests.design_lint_fixtures.connector_peer_pin_all_open import (
    generic_open_part_id_peer_netlist,
    generic_partial_open_part_id_peer_netlist,
)
from tests.verify_design_lint_support import (
    clear_connectivity_expectations,
    connector_lint_policy,
    create_connector_lint_project,
    synthetic_native_netlist,
)
from tests.verify_support import runner_environment

PeerPowerPinScenario = Literal[
    "generic-divergence",
    "named-open",
    "named-divergence",
    "connector-named-input-all-open",
    "connector-named-output-all-open",
    "connector-footprint-named-input-all-open",
    "connector-footprint-named-input-divergence",
    "connector-footprint-named-output-all-open",
    "connector-named-open",
    "connector-named-divergence",
    "connector-named-output-divergence",
    "connector-named-output-open",
    "connector-generic-output-open-outlier-unanchored",
    "connector-generic-output-all-open-unanchored",
    "connector-generic-input-all-open-unanchored",
    "connector-generic-input-all-open",
    "connector-generic-output-all-open",
]


def _peer_power_pin_netlist(scenario: PeerPowerPinScenario, *, fault: bool) -> NetlistContract:
    """Build the small typed peer netlist for one verification gate scenario."""
    if scenario == "generic-divergence":
        builder = generic_peer_power_input_netlist
        assignments = ("SYNTHETIC_RAIL_A", "SYNTHETIC_RAIL_B") if fault else ("+3V3", "+3V3")
    elif scenario == "named-open":
        builder = named_peer_power_input_netlist
        assignments = ("SYNTHETIC_RAIL_A", None) if fault else ("+3V3", "+3V3")
    elif scenario == "named-divergence":
        builder = named_peer_power_input_netlist
        assignments = ("SYNTHETIC_RAIL_A", "SYNTHETIC_RAIL_B") if fault else ("+3V3", "+3V3")
    elif scenario == "connector-named-open":
        return named_connector_power_alias_netlist(
            assignments=("SYNTHETIC_RAIL_A", None) if fault else ("+3V3", "+3V3"),
            part_ids=("SYNTHETIC-POWER-INPUT-PEER", "SYNTHETIC-POWER-INPUT-PEER"),
            target_functions=("BIAS_IN", "BIAS_IN"),
            target_types=("power_in", "power_in"),
        )
    elif scenario == "connector-named-input-all-open":
        return named_connector_power_alias_netlist(
            assignments=(None, None) if fault else ("+3V3", "+3V3"),
            part_ids=("SYNTHETIC-POWER-INPUT-PEER", "SYNTHETIC-POWER-INPUT-PEER"),
            target_functions=("BIAS_IN", "BIAS_IN"),
            target_types=("power_in", "power_in"),
        )
    elif scenario == "connector-named-output-all-open":
        return named_connector_power_alias_netlist(
            assignments=(None, None) if fault else ("+3V3", "+3V3"),
            part_ids=("SYNTHETIC-POWER-OUTPUT-PEER", "SYNTHETIC-POWER-OUTPUT-PEER"),
            target_functions=("BIAS_OUT", "BIAS_OUT"),
            target_types=("power_out", "power_out"),
        )
    elif scenario == "connector-footprint-named-input-all-open":
        return named_power_input_all_open_netlist(
            target_assignments=(None, None) if fault else ("BIAS", "BIAS"),
        )
    elif scenario == "connector-footprint-named-input-divergence":
        return named_power_input_divergence_netlist(
            target_assignments=("BIAS_A", "BIAS_B") if fault else ("BIAS", "BIAS"),
        )
    elif scenario == "connector-footprint-named-output-all-open":
        return named_power_output_all_open_netlist(
            target_assignments=(None, None) if fault else ("BIAS_OUT", "BIAS_OUT"),
        )
    elif scenario == "connector-named-divergence":
        return named_connector_power_alias_netlist(
            assignments=("SYNTHETIC_RAIL_A", "SYNTHETIC_RAIL_B") if fault else ("+3V3", "+3V3"),
            part_ids=("SYNTHETIC-POWER-INPUT-PEER", "SYNTHETIC-POWER-INPUT-PEER"),
            target_functions=("BIAS_IN", "BIAS_IN"),
            target_types=("power_in", "power_in"),
        )
    elif scenario == "connector-named-output-divergence":
        return named_connector_power_alias_netlist(
            assignments=("SYNTHETIC_RAIL_A", "SYNTHETIC_RAIL_B") if fault else ("+3V3", "+3V3"),
            part_ids=("SYNTHETIC-POWER-OUTPUT-PEER", "SYNTHETIC-POWER-OUTPUT-PEER"),
            target_functions=("BIAS_OUT", "BIAS_OUT"),
            target_types=("power_out", "power_out"),
        )
    elif scenario == "connector-named-output-open":
        return named_connector_power_alias_netlist(
            assignments=("SYNTHETIC_RAIL_A", None) if fault else ("+3V3", "+3V3"),
            part_ids=("SYNTHETIC-POWER-OUTPUT-PEER", "SYNTHETIC-POWER-OUTPUT-PEER"),
            target_functions=("BIAS_OUT", "BIAS_OUT"),
            target_types=("power_out", "power_out"),
        )
    elif scenario == "connector-generic-output-open-outlier-unanchored":
        return generic_partial_open_part_id_peer_netlist(
            assigned_references=("J1", "J2", "J3") if fault else ("J1", "J2", "J3", "J4"),
            target_pin_type="power_out",
            anchor_nets=(),
        )
    elif scenario == "connector-generic-output-all-open-unanchored":
        observed = generic_open_part_id_peer_netlist(
            target_pin_type="power_out",
            anchor_nets=tuple(f"PORT_{reference}" for reference in ("J1", "J2", "J3", "J4")),
        )
        if not fault:
            nets = dict(observed.nets)
            nets["VBUS"] = tuple(f"J{index}.2" for index in range(1, 5))
            observed = observed.model_copy(update={"nets": nets})
        return observed
    elif scenario == "connector-generic-input-all-open-unanchored":
        observed = generic_open_part_id_peer_netlist(
            target_pin_type="power_in",
            anchor_nets=tuple(f"PORT_{reference}" for reference in ("J1", "J2", "J3", "J4")),
        )
        if not fault:
            nets = dict(observed.nets)
            nets["VBUS"] = tuple(f"J{index}.2" for index in range(1, 5))
            observed = observed.model_copy(update={"nets": nets})
        return observed
    elif scenario == "connector-generic-input-all-open":
        observed = generic_open_part_id_peer_netlist(target_pin_type="power_in")
        if not fault:
            nets = dict(observed.nets)
            nets["VBUS"] = tuple(f"J{index}.2" for index in range(1, 5))
            observed = observed.model_copy(update={"nets": nets})
        return observed
    elif scenario == "connector-generic-output-all-open":
        observed = generic_open_part_id_peer_netlist(target_pin_type="power_out")
        if not fault:
            nets = dict(observed.nets)
            nets["VBUS"] = tuple(f"J{index}.2" for index in range(1, 5))
            observed = observed.model_copy(update={"nets": nets})
        return observed
    else:
        raise ValueError(f"unsupported peer power-pin scenario: {scenario}")
    return builder(assignments=assignments)


def synthetic_peer_power_pin_native(
    root: Path,
    output: Path,
    cli: str,
    projects: tuple[str, ...],
    *,
    scenario: PeerPowerPinScenario,
    fault: bool,
) -> CheckAllSummary:
    """Write a source-bound synthetic netlist for one peer-pin gate case."""
    observed = _peer_power_pin_netlist(scenario, fault=fault)
    return synthetic_native_netlist(
        root,
        output,
        cli,
        projects,
        peer_pin_netlist_xml(observed).encode("utf-8"),
    )


def _synthetic_peer_power_pin_validation(
    root: Path,
    request: NativeProjectValidationRequest,
    *,
    scenario: PeerPowerPinScenario,
    fault: bool,
) -> ValidationSummary:
    synthetic_peer_power_pin_native(
        root,
        request.output.parent,
        request.cli,
        ("controller",),
        scenario=scenario,
        fault=fault,
    )
    return read_model(request.output / "summary.json", ValidationSummary)


def verify_peer_power_pin_evidence(
    root: Path,
    *,
    scenario: PeerPowerPinScenario,
    fault: bool,
):
    """Run native-depth verify with deterministic peer power-pin evidence."""

    def run_native(project_root: Path, request: NativeProjectCheckRequest) -> CheckAllSummary:
        return synthetic_peer_power_pin_native(
            project_root,
            request.output,
            request.cli,
            request.project_ids or (),
            scenario=scenario,
            fault=fault,
        )

    with (
        runner_environment("10.0.0"),
        patch(
            "kicad_tooling.hwrepo.project_verification.run_native_project_check",
            side_effect=run_native,
        ),
    ):
        return verify(root, "controller", depth="native", runner="local")


def check_ci_with_peer_power_pin_evidence(
    root: Path,
    output_name: str,
    *,
    scenario: PeerPowerPinScenario,
    fault: bool,
):
    """Run check-all with deterministic peer power-pin native evidence."""
    with patch(
        "kicad_tooling.hwrepo.native_project_check.validate_project",
        side_effect=lambda project_root, request: _synthetic_peer_power_pin_validation(
            project_root,
            request,
            scenario=scenario,
            fault=fault,
        ),
    ):
        return check_all(
            root,
            root / "build" / output_name,
            "synthetic-kicad-cli",
            ["controller"],
        )


def create_peer_power_pin_lint_project(path: Path) -> Path:
    """Create a disposable public template checkout without connectivity expectations."""
    root = create_connector_lint_project(path)
    clear_connectivity_expectations(root, design_lint=connector_lint_policy())
    return root


__all__ = [
    "check_ci_with_peer_power_pin_evidence",
    "create_peer_power_pin_lint_project",
    "verify_peer_power_pin_evidence",
]
