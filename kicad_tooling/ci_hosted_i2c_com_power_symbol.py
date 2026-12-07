"""Digest-pinned native fixtures for I2C COM return-name review."""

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

I2C_COM_GLOBAL_POWER_SYMBOL_TOOLCHAINS = KICAD_10_NATIVE_TOOLCHAINS

_SOURCE_HASHES: Mapping[str, str] = MappingProxyType(
    {
        "control": "dc3efb177f2ddc8137f82bddac212bcae37e550d0cf288cdd70b08757f9e12ca",
        "fault": "7944d6588b855517095b6d9e65611203941d22102170dd31e9caf4815e501be5",
    }
)


def i2c_com_global_power_symbol_fixture_lane(
    root: Path, *, version: str, image: str, log: HostedLog
) -> None:
    """Repeat native exports and compare contextual COM fault/control cases."""
    named_rail_fixture_lane(
        root,
        version=version,
        image=image,
        log=log,
        protocol="i2c",
        feature="com-global-power-symbol",
        rule_id="bus.i2c_signal_on_named_rail",
        fixture_directory="i2c-com-global-power-symbol",
        source_hashes=_SOURCE_HASHES,
        expected_nets={
            "fault": {"COM": ("U1.1",), "I2C_SDA": ("U1.2",)},
            "control": {"COM": ("U1.1",), "I2C_SDA": ("U1.2",)},
        },
        expected_subjects={
            "fault": ("U1.1: I2C_SCL on return-like net COM",),
            "control": (),
        },
        evaluation_request_factory=_contextual_request,
        stage_prefix_override="i2c-com-global-power-symbol-fixture",
    )


def _contextual_request(
    project_id: str,
    coach: ContractCoachReport,
    source: Path,
    netlist_path: Path,
) -> DesignLintEvaluationRequest:
    """Bind placed global power-symbol names to this native I2C netlist."""
    if coach.netlist_sha256 is None:
        raise ValueError("Contextual I2C COM fixture requires the current netlist digest")
    source_path = f"tests/fixtures/design_lint/i2c-com-global-power-symbol/{source.name}"
    context = source_bound_power_symbol_context(
        source=source,
        source_path=source_path,
        project_directory="tests/fixtures/design_lint/i2c-com-global-power-symbol",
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
