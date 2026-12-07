"""Digest-pinned native fixtures for CAN COM return-name review."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType

from .ci_hosted_kicad10_images import KICAD_10_NATIVE_TOOLCHAINS
from .ci_hosted_named_rail_fixtures import named_rail_fixture_lane
from .ci_hosted_power_symbol_context import source_bound_power_symbol_context
from .ci_hosted_support import HostedLog
from .hwrepo.contract_coach_models import ContractCoachReport
from .hwrepo.design_lint_component_coverage import ComponentMapCoverageInputs
from .hwrepo.design_lint_evaluation_types import DesignLintEvaluationRequest
from .hwrepo.design_lint_policy_models import DesignLintPolicy

CAN_COM_GLOBAL_POWER_SYMBOL_TOOLCHAINS = KICAD_10_NATIVE_TOOLCHAINS

_SOURCE_HASHES: Mapping[str, str] = MappingProxyType(
    {
        "control": "34923a91594650d5436801ff7c0f0802bb5a8b09ae54b357fd8bd56dcfce57df",
        "fault": "c57b8b91dcde3e6664c06b326e51425408a67c75bd9477f84af87947da5635dd",
    }
)


def can_com_global_power_symbol_fixture_lane(
    root: Path, *, version: str, image: str, log: HostedLog
) -> None:
    """Repeat native exports and compare contextual COM fault/control cases."""
    named_rail_fixture_lane(
        root,
        version=version,
        image=image,
        log=log,
        protocol="can",
        feature="com-global-power-symbol",
        rule_id="bus.can_signal_on_named_rail",
        fixture_directory="can-com-global-power-symbol",
        source_hashes=_SOURCE_HASHES,
        expected_nets={
            "fault": {"COM": ("U1.1",), "CAN1_RX": ("U1.2",)},
            "control": {"COM": ("U1.1",), "CAN1_RX": ("U1.2",)},
        },
        expected_subjects={
            "fault": ("U1.1: CAN1_TX on return-like net COM",),
            "control": (),
        },
        evaluation_request_factory=_contextual_request,
        stage_prefix_override="can-com-global-power-symbol-fixture",
    )


def _contextual_request(
    project_id: str,
    coach: ContractCoachReport,
    source: Path,
    netlist_path: Path,
) -> DesignLintEvaluationRequest:
    """Bind placed global power-symbol names to this native CAN netlist."""
    if coach.netlist_sha256 is None:
        raise ValueError("Contextual CAN COM fixture requires the current netlist digest")
    source_path = f"tests/fixtures/design_lint/can-com-global-power-symbol/{source.name}"
    context = source_bound_power_symbol_context(
        source=source,
        source_path=source_path,
        project_directory="tests/fixtures/design_lint/can-com-global-power-symbol",
        netlist_path=netlist_path,
        netlist_sha256=coach.netlist_sha256,
        expected_source_sha256=_SOURCE_HASHES[source.stem],
    )
    return DesignLintEvaluationRequest(
        project_id=project_id,
        coach=coach,
        policy=DesignLintPolicy(),
        component_map_coverage=ComponentMapCoverageInputs(),
        schematic_power_symbols=context,
    )
