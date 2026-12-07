"""Digest-pinned native fixtures for JTAG COM return-name review."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType

from .ci_hosted_kicad10_images import KICAD_10_NATIVE_TOOLCHAINS
from .ci_hosted_named_rail_fixtures import named_rail_fixture_lane
from .ci_hosted_power_symbol_context import source_bound_power_symbol_evaluation_request
from .ci_hosted_support import HostedLog
from .hwrepo.contract_coach_models import ContractCoachReport
from .hwrepo.design_lint_evaluation_types import DesignLintEvaluationRequest

JTAG_COM_GLOBAL_POWER_SYMBOL_TOOLCHAINS = KICAD_10_NATIVE_TOOLCHAINS

_SOURCE_HASHES: Mapping[str, str] = MappingProxyType(
    {
        "control": "0cde62e184714957ba4a7ebd81ac0e46240a00e66a58e31bcba9dd11287e4310",
        "fault": "5edf03828fc9421205d7b7d6eb1fd37fd2b2287b4416ec12505f415153d36bf0",
    }
)


def jtag_com_global_power_symbol_fixture_lane(
    root: Path, *, version: str, image: str, log: HostedLog
) -> None:
    """Repeat native exports and compare contextual COM fault/control cases."""
    named_rail_fixture_lane(
        root,
        version=version,
        image=image,
        log=log,
        protocol="jtag",
        feature="com-global-power-symbol",
        rule_id="bus.jtag_signal_on_named_rail",
        fixture_directory="jtag-com-global-power-symbol",
        source_hashes=_SOURCE_HASHES,
        expected_nets={
            "fault": {
                "COM": ("U1.1",),
                "JTAG_TMS": ("U1.2",),
                "JTAG_TDI": ("U1.3",),
                "JTAG_TDO": ("U1.4",),
            },
            "control": {
                "COM": ("U1.1",),
                "JTAG_TMS": ("U1.2",),
                "JTAG_TDI": ("U1.3",),
                "JTAG_TDO": ("U1.4",),
            },
        },
        expected_subjects={
            "fault": ("U1.1: JTAG_TCK on return-like net COM",),
            "control": (),
        },
        evaluation_request_factory=_contextual_request,
        stage_prefix_override="jtag-com-global-power-symbol-fixture",
    )


def _contextual_request(
    project_id: str,
    coach: ContractCoachReport,
    source: Path,
    netlist_path: Path,
) -> DesignLintEvaluationRequest:
    """Bind placed global power-symbol names to this native JTAG netlist."""
    return source_bound_power_symbol_evaluation_request(
        project_id,
        coach,
        source,
        netlist_path,
        fixture_directory="jtag-com-global-power-symbol",
        expected_source_sha256=_SOURCE_HASHES[source.stem],
    )
