"""Digest-pinned native fixtures for contextual COM return-name review."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType

from .ci_hosted_kicad10_images import KICAD_10_NATIVE_TOOLCHAINS
from .ci_hosted_named_rail_fixtures import named_rail_fixture_lane
from .ci_hosted_support import HostedLog
from .hwrepo.contract_coach_models import ContractCoachReport
from .hwrepo.design_lint_component_coverage import ComponentMapCoverageInputs
from .hwrepo.design_lint_evaluation_types import DesignLintEvaluationRequest
from .hwrepo.design_lint_policy_models import DesignLintPolicy
from .hwrepo.evidence import digest, digest_bytes
from .hwrepo.schematic_geometry_models import (
    SchematicSourceFile,
    VerifiedSchematicSourceTree,
)
from .hwrepo.schematic_power_symbols import schematic_power_symbol_names

USB_COM_GLOBAL_POWER_SYMBOL_TOOLCHAINS = KICAD_10_NATIVE_TOOLCHAINS

_SOURCE_HASHES: Mapping[str, str] = MappingProxyType(
    {
        "control": "409e3a80f947002a388ab613963bdd3a734717347916acf4d62ad9057297aecf",
        "fault": "4b4ef9e478063eb37042ffbc8a788cd3dc7aa37c3681f71ee15fd713e2bf257a",
    }
)


def usb_com_global_power_symbol_fixture_lane(
    root: Path, *, version: str, image: str, log: HostedLog
) -> None:
    """Repeat native exports and contextual COM review on one pinned image."""
    named_rail_fixture_lane(
        root,
        version=version,
        image=image,
        log=log,
        protocol="usb",
        feature="com-global-power-symbol",
        rule_id="bus.usb_signal_on_named_rail",
        fixture_directory="usb-com-global-power-label",
        source_hashes=_SOURCE_HASHES,
        expected_nets={
            "fault": {
                "COM": ("J1.1", "U1.1"),
                "USB_D-": ("J1.2", "U1.2"),
            },
            "control": {
                "COM": ("J1.1", "U1.1"),
                "USB_D-": ("J1.2", "U1.2"),
            },
        },
        expected_subjects={
            "fault": (
                "J1.1: D+ on return-like net COM",
                "U1.1: USB_DP on return-like net COM",
            ),
            "control": (),
        },
        evaluation_request_factory=_contextual_request,
        stage_prefix_override="usb-com-global-power-label-fixture",
    )


def _contextual_request(
    project_id: str,
    coach: ContractCoachReport,
    source: Path,
    netlist_path: Path,
) -> DesignLintEvaluationRequest:
    """Build the normal typed evaluator request from native and source evidence."""
    if coach.netlist_sha256 is None or digest(netlist_path) != coach.netlist_sha256:
        raise ValueError("Contextual COM fixture requires the current netlist digest")
    contents = source.read_bytes()
    if digest_bytes(contents) != _SOURCE_HASHES.get(source.stem):
        raise ValueError("Contextual COM fixture source changed during native evaluation")
    source_path = f"tests/fixtures/design_lint/usb-com-global-power-label/{source.name}"
    source_file = SchematicSourceFile(
        source_path=source_path,
        source_sha256=digest_bytes(contents),
        contents=contents,
    )
    source_tree = VerifiedSchematicSourceTree(
        root_path=source_path,
        project_directory="tests/fixtures/design_lint/usb-com-global-power-label",
        source_files=(source_file,),
    )
    context = schematic_power_symbol_names(
        source_tree,
        netlist_sha256=coach.netlist_sha256,
    )
    return DesignLintEvaluationRequest(
        project_id=project_id,
        coach=coach,
        policy=DesignLintPolicy(),
        component_map_coverage=ComponentMapCoverageInputs(),
        schematic_power_symbols=context,
    )
