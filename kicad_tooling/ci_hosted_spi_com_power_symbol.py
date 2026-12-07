"""Digest-pinned native fixtures for SPI COM return-name review."""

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

SPI_COM_GLOBAL_POWER_SYMBOL_TOOLCHAINS = KICAD_10_NATIVE_TOOLCHAINS

_SOURCE_HASHES: Mapping[str, str] = MappingProxyType(
    {
        "control": "9320c79a24356bb7e2b23b66dba797f0678bcf9edc691b5d6e51c38b8cbc9be7",
        "fault": "6171b741b2d132c052346dcf03647f37b8f2d54f42b9162566ace2a2812ac731",
    }
)


def spi_com_global_power_symbol_fixture_lane(
    root: Path, *, version: str, image: str, log: HostedLog
) -> None:
    """Repeat native exports and compare contextual COM fault/control cases."""
    named_rail_fixture_lane(
        root,
        version=version,
        image=image,
        log=log,
        protocol="spi",
        feature="com-global-power-symbol",
        rule_id="bus.spi_signal_on_named_rail",
        fixture_directory="spi-com-global-power-symbol",
        source_hashes=_SOURCE_HASHES,
        expected_nets={
            "fault": {"COM": ("U1.1",), "SPI1_MOSI": ("U1.2",)},
            "control": {"COM": ("U1.1",), "SPI1_MOSI": ("U1.2",)},
        },
        expected_subjects={
            "fault": ("U1.1: SPI1_SCK on return-like net COM",),
            "control": (),
        },
        evaluation_request_factory=_contextual_request,
        stage_prefix_override="spi-com-global-power-symbol-fixture",
    )


def _contextual_request(
    project_id: str,
    coach: ContractCoachReport,
    source: Path,
    netlist_path: Path,
) -> DesignLintEvaluationRequest:
    """Bind placed global power-symbol names to this native SPI netlist."""
    return source_bound_power_symbol_evaluation_request(
        project_id,
        coach,
        source,
        netlist_path,
        fixture_directory="spi-com-global-power-symbol",
        expected_source_sha256=_SOURCE_HASHES[source.stem],
    )
