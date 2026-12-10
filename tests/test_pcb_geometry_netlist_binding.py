"""Mapped PCB geometry coverage must match the admitted native netlist."""

from __future__ import annotations

import hashlib

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_pcb_coverage_common import map_sha256
from kicad_tooling.hwrepo.models import (
    ContractCoachReport,
    DesignLintPolicy,
    NetlistContract,
)
from kicad_tooling.hwrepo.pcb_rf_antenna_models import PcbRfModuleAntennaMap
from kicad_tooling.hwrepo.pcb_thermal_via_models import PcbThermalViaCoverageReport
from kicad_tooling.hwrepo.pcb_thermal_vias import pcb_thermal_via_entries
from kicad_tooling.hwrepo.pcb_touch_pad_clearance import touch_pad_clearance_entries
from tests.pcb_rf_antenna_support import (
    lint_report as rf_lint_report,
)
from tests.pcb_rf_antenna_support import (
    netlist as rf_netlist,
)
from tests.pcb_rf_antenna_support import (
    requirement as rf_requirement,
)
from tests.pcb_rf_antenna_support import (
    snapshot as rf_snapshot,
)
from tests.pcb_thermal_vias_support import (
    mapping as thermal_via_mapping,
)
from tests.pcb_thermal_vias_support import (
    snapshot as thermal_via_snapshot,
)
from tests.pcb_touch_pad_clearance_support import (
    clearance_map,
)
from tests.pcb_touch_pad_clearance_support import (
    coverage_report as touch_pad_coverage_report,
)
from tests.pcb_touch_pad_clearance_support import (
    netlist as touch_pad_netlist,
)
from tests.pcb_touch_pad_clearance_support import (
    snapshot as touch_pad_snapshot,
)
from tests.test_pcb_keepouts import (
    area as keepout_area,
)
from tests.test_pcb_keepouts import (
    coverage_report as keepout_coverage_report,
)
from tests.test_pcb_keepouts import (
    mapping_for as keepout_mapping,
)
from tests.test_pcb_keepouts import (
    snapshot as keepout_snapshot,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.pcb_lint]

_CURRENT_NETLIST = "d" * 64
_STALE_NETLIST = "e" * 64


def _coach(
    project_id: str,
    *,
    observed: NetlistContract,
    board_path: str,
    board_sha256: str,
) -> ContractCoachReport:
    return ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id=project_id,
        observed=observed,
        netlist_sha256=_CURRENT_NETLIST,
        source_hashes={board_path: board_sha256},
    )


def test_keepout_coverage_blocks_when_only_the_netlist_is_stale() -> None:
    expected = keepout_area()
    authored = keepout_mapping(expected)
    observed_board = keepout_snapshot((expected,))
    stale = keepout_coverage_report(authored, observed_board).model_copy(
        update={"netlist_sha256": _STALE_NETLIST}
    )
    policy = DesignLintPolicy(pcb_keepout_map=authored)

    report = evaluate(
        "synthetic-keepout-netlist-drift",
        _coach(
            "synthetic-keepout-netlist-drift",
            observed=NetlistContract(components={}, nets={}),
            board_path=stale.board_path or "kicad/synthetic.kicad_pcb",
            board_sha256=stale.board_sha256 or "a" * 64,
        ),
        policy,
        pcb_keepout_coverage=stale,
    )

    coverage = report.pcb_keepout_coverage
    assert coverage.status == "BLOCKED"
    assert coverage.entries == ()
    assert coverage.map_sha256 == map_sha256(authored)
    assert "current native netlist" in (coverage.issue or "")


def test_rf_antenna_coverage_blocks_when_only_the_netlist_is_stale() -> None:
    authored = PcbRfModuleAntennaMap(
        basis="Synthetic RF antenna source-binding review",
        requirements=(rf_requirement(),),
    )
    observed_netlist = rf_netlist()
    observed_board = rf_snapshot()
    policy = DesignLintPolicy(pcb_rf_module_antenna_map=authored)
    source_current = rf_lint_report(
        policy=policy,
        source_netlist=observed_netlist,
        observed_board=observed_board,
    ).pcb_rf_module_antenna_coverage
    stale = source_current.model_copy(update={"netlist_sha256": _STALE_NETLIST})

    report = evaluate(
        "synthetic-rf-netlist-drift",
        _coach(
            "synthetic-rf-netlist-drift",
            observed=observed_netlist,
            board_path=stale.board_path or "projects/synthetic/synthetic.kicad_pcb",
            board_sha256=stale.board_sha256 or "a" * 64,
        ),
        policy,
        pcb_rf_module_antenna_coverage=stale,
    )

    coverage = report.pcb_rf_module_antenna_coverage
    assert coverage.status == "BLOCKED"
    assert coverage.entries == ()
    assert coverage.map_sha256 == map_sha256(authored)
    assert "current native netlist" in (coverage.issue or "")


def test_touch_pad_coverage_blocks_when_only_the_netlist_is_stale() -> None:
    authored = clearance_map()
    observed_netlist = touch_pad_netlist()
    observed_board = touch_pad_snapshot()
    (entry,) = touch_pad_clearance_entries(authored, observed_board, observed_netlist)
    stale = touch_pad_coverage_report(authored=authored, entry=entry).model_copy(
        update={"netlist_sha256": _STALE_NETLIST}
    )
    policy = DesignLintPolicy(pcb_touch_pad_clearance_map=authored)

    report = evaluate(
        "synthetic-touch-pad-netlist-drift",
        _coach(
            "synthetic-touch-pad-netlist-drift",
            observed=observed_netlist,
            board_path=stale.board_path or "projects/synthetic/board.kicad_pcb",
            board_sha256=stale.board_sha256 or "a" * 64,
        ),
        policy,
        pcb_touch_pad_clearance_coverage=stale,
    )

    coverage = report.pcb_touch_pad_clearance_coverage
    assert coverage.status == "BLOCKED"
    assert coverage.entries == ()
    assert coverage.map_sha256 == map_sha256(authored)
    assert "current native netlist" in (coverage.issue or "")


def test_thermal_via_coverage_blocks_when_only_the_netlist_is_stale() -> None:
    authored = thermal_via_mapping()
    observed_board = thermal_via_snapshot(((40_000, 0, "F.Cu", "In1.Cu", True),))
    entries = pcb_thermal_via_entries(authored, observed_board)
    stale = PcbThermalViaCoverageReport(
        status="COMPLETE",
        mode="review",
        map_sha256=map_sha256(authored),
        board_path="projects/synthetic/board.kicad_pcb",
        board_sha256=observed_board.board_sha256,
        snapshot_path="build/design-lint/thermal-via-snapshot.json",
        snapshot_sha256=hashlib.sha256(observed_board.model_dump_json().encode()).hexdigest(),
        probe_sha256=observed_board.probe_sha256,
        kicad_version=observed_board.kicad_version,
        image=observed_board.image,
        netlist_sha256=_STALE_NETLIST,
        entries=entries,
    )
    policy = DesignLintPolicy(pcb_thermal_via_map=authored)

    report = evaluate(
        "synthetic-thermal-via-netlist-drift",
        _coach(
            "synthetic-thermal-via-netlist-drift",
            observed=NetlistContract(components={}, nets={}),
            board_path=stale.board_path or "projects/synthetic/board.kicad_pcb",
            board_sha256=stale.board_sha256 or "a" * 64,
        ),
        policy,
        pcb_thermal_via_coverage=stale,
    )

    coverage = report.pcb_thermal_via_coverage
    assert coverage.status == "BLOCKED"
    assert coverage.entries == ()
    assert coverage.map_sha256 == map_sha256(authored)
    assert "current native netlist" in (coverage.issue or "")
