"""Digest-pinned native fixtures for serial COM return-name review."""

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

SERIAL_COM_GLOBAL_POWER_SYMBOL_TOOLCHAINS = KICAD_10_NATIVE_TOOLCHAINS

_SOURCE_HASHES: Mapping[str, str] = MappingProxyType(
    {
        "control": "54bb3eee6cf6a1b1a504733b0e1fc795c850a5b9acc82d4859de2212f57dfbc8",
        "fault": "9827f3d9a93f342bbe2b7f922a7f7a0dc42e1513937b75d7ae6b7ea6f3a1d0af",
    }
)


def serial_com_global_power_symbol_fixture_lane(
    root: Path, *, version: str, image: str, log: HostedLog
) -> None:
    """Repeat native exports and compare contextual COM fault/control cases."""
    named_rail_fixture_lane(
        root,
        version=version,
        image=image,
        log=log,
        protocol="serial",
        feature="com-global-power-symbol",
        rule_id="bus.serial_signal_on_named_rail",
        fixture_directory="serial-com-global-power-symbol",
        source_hashes=_SOURCE_HASHES,
        expected_nets={
            "fault": {"COM": ("U1.1",), "USART1_RX": ("U1.2",)},
            "control": {"COM": ("U1.1",), "USART1_RX": ("U1.2",)},
        },
        expected_subjects={
            "fault": ("U1.1: USART1_TX on return-like net COM",),
            "control": (),
        },
        evaluation_request_factory=_contextual_request,
        stage_prefix_override="serial-com-global-power-symbol-fixture",
    )


def _contextual_request(
    project_id: str,
    coach: ContractCoachReport,
    source: Path,
    netlist_path: Path,
) -> DesignLintEvaluationRequest:
    """Bind parsed global-symbol names to this exact synthetic native export."""
    if coach.netlist_sha256 is None:
        raise ValueError("Contextual COM fixture requires the current netlist digest")
    source_path = f"tests/fixtures/design_lint/serial-com-global-power-symbol/{source.name}"
    context = source_bound_power_symbol_context(
        source=source,
        source_path=source_path,
        project_directory="tests/fixtures/design_lint/serial-com-global-power-symbol",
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
