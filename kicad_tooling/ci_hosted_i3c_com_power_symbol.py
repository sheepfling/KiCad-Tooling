"""Digest-pinned native fixtures for I3C COM return-name review."""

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

I3C_COM_GLOBAL_POWER_SYMBOL_TOOLCHAINS = KICAD_10_NATIVE_TOOLCHAINS

_SOURCE_HASHES: Mapping[str, str] = MappingProxyType(
    {
        "control": "b53ad5804ab4b95c19dd26fb8d4883d3d58deed50ffe8060927f896d706ca165",
        "fault": "801eddacb6dd5df4bf7d1ae48928724d8df5c48fd06b0e45eb5c69daf6841b6c",
    }
)


def i3c_com_global_power_symbol_fixture_lane(
    root: Path, *, version: str, image: str, log: HostedLog
) -> None:
    """Repeat native exports and compare contextual COM fault/control cases."""
    named_rail_fixture_lane(
        root,
        version=version,
        image=image,
        log=log,
        protocol="i3c",
        feature="com-global-power-symbol",
        rule_id="bus.i3c_signal_on_named_rail",
        fixture_directory="i3c-com-global-power-symbol",
        source_hashes=_SOURCE_HASHES,
        expected_nets={
            "fault": {"COM": ("U1.1",), "I3C1_SCL_BUS": ("U1.2",)},
            "control": {"COM": ("U1.1",), "I3C1_SCL_BUS": ("U1.2",)},
        },
        expected_subjects={
            "fault": ("U1.1: I3C SDA on return-like net COM",),
            "control": (),
        },
        evaluation_request_factory=_contextual_request,
        stage_prefix_override="i3c-com-global-power-symbol-fixture",
    )


def _contextual_request(
    project_id: str,
    coach: ContractCoachReport,
    source: Path,
    netlist_path: Path,
) -> DesignLintEvaluationRequest:
    """Bind placed global power-symbol names to this native I3C netlist."""
    return source_bound_power_symbol_evaluation_request(
        project_id,
        coach,
        source,
        netlist_path,
        fixture_directory="i3c-com-global-power-symbol",
        expected_source_sha256=_SOURCE_HASHES[source.stem],
    )
