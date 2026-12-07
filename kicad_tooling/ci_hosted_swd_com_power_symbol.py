"""Digest-pinned native fixtures for SWD COM return-name review."""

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

SWD_COM_GLOBAL_POWER_SYMBOL_TOOLCHAINS = KICAD_10_NATIVE_TOOLCHAINS

_SOURCE_HASHES: Mapping[str, str] = MappingProxyType(
    {
        "control": "184a6f42d5d6806b5a6c402c3a2579688561268ccb5f93729d65dc7d43cad736",
        "fault": "7347af8a2a7d73a8bd0ac0315d1ae84b8cf1ed19917d21c199d5ed29fcb4516d",
    }
)


def swd_com_global_power_symbol_fixture_lane(
    root: Path, *, version: str, image: str, log: HostedLog
) -> None:
    """Repeat native exports and compare contextual COM fault/control cases."""
    named_rail_fixture_lane(
        root,
        version=version,
        image=image,
        log=log,
        protocol="swd",
        feature="com-global-power-symbol",
        rule_id="bus.swd_signal_on_named_rail",
        fixture_directory="swd-com-global-power-symbol",
        source_hashes=_SOURCE_HASHES,
        expected_nets={
            "fault": {
                "COM": ("U1.1",),
                "SYS_JTCK-SWCLK": ("U1.2",),
                "SWO_TRACE": ("U1.3",),
                "nRESET_LINE": ("U1.4",),
            },
            "control": {
                "COM": ("U1.1",),
                "SYS_JTCK-SWCLK": ("U1.2",),
                "SWO_TRACE": ("U1.3",),
                "nRESET_LINE": ("U1.4",),
            },
        },
        expected_pin_functions={
            "U1.1": "SYS_JTMS-SWDIO",
            "U1.2": "SYS_JTCK-SWCLK",
            "U1.3": "SWO",
            "U1.4": "nRESET",
        },
        expected_subjects={
            "fault": ("U1.1: SYS_JTMS-SWDIO on return-like net COM",),
            "control": (),
        },
        evaluation_request_factory=_contextual_request,
        stage_prefix_override="swd-com-global-power-symbol-fixture",
    )


def _contextual_request(
    project_id: str,
    coach: ContractCoachReport,
    source: Path,
    netlist_path: Path,
) -> DesignLintEvaluationRequest:
    """Bind placed global power-symbol names to this native SWD netlist."""
    return source_bound_power_symbol_evaluation_request(
        project_id,
        coach,
        source,
        netlist_path,
        fixture_directory="swd-com-global-power-symbol",
        expected_source_sha256=_SOURCE_HASHES[source.stem],
    )
