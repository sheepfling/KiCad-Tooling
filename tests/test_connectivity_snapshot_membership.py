"""Complete snapshots must preserve the full native net membership."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_connectivity_snapshot_models import (
    DesignLintConnectivitySnapshot,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


def _snapshot_data() -> dict[str, object]:
    return {
        "project_id": "synthetic-board",
        "source_hashes": {"board.kicad_sch": "a" * 64},
        "netlist_sha256": "b" * 64,
        "kicad_version": "10.0.5",
        "toolchain_image": "example@sha256:" + "c" * 64,
        "coverage": "COMPLETE",
        "pin_states": {
            "J1.1": {"net": "GND", "peers": ("J2.1", "U1.1")},
            "J2.1": {"net": "GND", "peers": ("J1.1", "U1.1")},
            "U1.1": {"net": "GND", "peers": ("J1.1", "J2.1")},
            "U1.2": {"net": None, "peers": (), "explicitly_open": True},
        },
    }


def test_complete_snapshot_accepts_all_members_and_unassigned_pins() -> None:
    snapshot = DesignLintConnectivitySnapshot.model_validate(_snapshot_data())
    assert snapshot.pin_states["J1.1"].peers == ("J2.1", "U1.1")
    assert snapshot.pin_states["U1.2"].net is None


def test_complete_snapshot_rejects_symmetric_but_missing_net_peers() -> None:
    data = _snapshot_data()
    data["pin_states"] = {
        "J1.1": {"net": "GND", "peers": ("J2.1",)},
        "J2.1": {"net": "GND", "peers": ("J1.1",)},
        "U1.1": {"net": "GND", "peers": ()},
    }
    with pytest.raises(ValidationError, match="every native net member"):
        DesignLintConnectivitySnapshot.model_validate(data)


def test_partial_snapshot_can_retain_incomplete_membership() -> None:
    data = _snapshot_data()
    data.update(
        coverage="PARTIAL",
        issue="Native inventory incomplete",
        pin_states={
            "J1.1": {"net": "GND", "peers": ()},
            "U1.1": {"net": "GND", "peers": ()},
        },
    )
    assert DesignLintConnectivitySnapshot.model_validate(data).coverage == "PARTIAL"


def test_empty_inventory_cannot_claim_complete_coverage() -> None:
    data = _snapshot_data() | {"pin_states": {}}
    with pytest.raises(ValidationError, match="inventory at least one pin"):
        DesignLintConnectivitySnapshot.model_validate(data)

    partial = DesignLintConnectivitySnapshot.model_validate(
        data | {"coverage": "PARTIAL", "issue": "Native inventory unavailable"}
    )
    assert not partial.pin_states
