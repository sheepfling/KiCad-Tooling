"""Revision comparison follows physical pin identity across reference casing."""

import pytest

from kicad_tooling.hwrepo.design_lint_connectivity_snapshot import (
    compare_connectivity_snapshots,
    compare_pin_metadata_snapshots,
)
from kicad_tooling.hwrepo.design_lint_connectivity_snapshot_models import (
    DesignLintConnectivitySnapshot,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


def _snapshot(lower: bool, changed: bool = False) -> DesignLintConnectivitySnapshot:
    a, b = ("j1.1", "u1.1") if lower else ("J1.1", "U1.1")
    net = "OTHER" if changed else "GND"
    return DesignLintConnectivitySnapshot.model_validate(
        {
            "project_id": "synthetic",
            "source_hashes": {"board.kicad_sch": "a" * 64},
            "netlist_sha256": "b" * 64,
            "kicad_version": "10.0.5",
            "toolchain_image": "synthetic",
            "coverage": "COMPLETE",
            "pin_states": {a: {"net": net, "peers": (b,)}, b: {"net": net, "peers": (a,)}},
            "pin_metadata": {a: {"function": "RETURN" if changed else "GND"}},
            "pin_metadata_coverage": "PARTIAL",
        }
    )


def test_case_only_reference_changes_do_not_appear_as_rewiring() -> None:
    before, after = _snapshot(False), _snapshot(True)
    assert not compare_connectivity_snapshots(before, after)
    assert not compare_pin_metadata_snapshots(before, after)


def test_case_change_preserves_real_net_and_role_changes() -> None:
    before, after = _snapshot(False), _snapshot(True, changed=True)
    assert [item.pin for item in compare_connectivity_snapshots(before, after)] == ["j1.1", "u1.1"]
    changes = compare_pin_metadata_snapshots(before, after)
    assert len(changes) == 1
    assert changes[0].pin == "j1.1"
    assert changes[0].fields_changed == ("function",)
