"""Exact-version native acceptance for diode rail-orientation lint."""

from __future__ import annotations

from pathlib import Path, PurePosixPath
from types import MappingProxyType

from .ci_hosted_component_lint import component_lint_fixture_lane
from .ci_hosted_component_lint_models import ComponentLintFixtureCase
from .ci_hosted_support import HostedLog
from .hwrepo.component_diode_rail_orientation import RULE_ID

DIODE_RAIL_FIXTURE_CASES = MappingProxyType(
    {
        "fault_numeric": "diode-rail-orientation-native/fault.kicad_sch",
        "fault_return": "diode-rail-orientation-native/fault-return.kicad_sch",
        "control": "diode-rail-orientation-native/control.kicad_sch",
    }
)
DIODE_RAIL_FIXTURE_SPECS = (
    ComponentLintFixtureCase(
        "fault_numeric",
        PurePosixPath("diode-rail-orientation-native/fault.kicad_sch"),
        ("D1: diode anode is below its cathode on named rails",),
    ),
    ComponentLintFixtureCase(
        "fault_return",
        PurePosixPath("diode-rail-orientation-native/fault-return.kicad_sch"),
        ("D1: diode anode is below its cathode on named rails",),
    ),
    ComponentLintFixtureCase(
        "control",
        PurePosixPath("diode-rail-orientation-native/control.kicad_sch"),
    ),
)


def diode_rail_fixture_lane(
    root: Path,
    *,
    project: str,
    image: str,
    log: HostedLog,
) -> None:
    """Run exact-version fault/control exports for diode rail orientation."""
    component_lint_fixture_lane(
        root,
        project=project,
        image=image,
        log=log,
        fixture_prefix="diode-rail-fixture",
        project_id_prefix="synthetic-diode-rail",
        rule_id=RULE_ID,
        cases=DIODE_RAIL_FIXTURE_SPECS,
    )
