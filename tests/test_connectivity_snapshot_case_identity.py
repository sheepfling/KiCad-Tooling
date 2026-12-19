"""Snapshot identities cannot alias a physical pin by case."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_connectivity_snapshot import capture_connectivity_snapshot
from kicad_tooling.hwrepo.design_lint_connectivity_snapshot_models import (
    DesignLintConnectivitySnapshot,
)
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


def _data() -> dict[str, object]:
    return {
        "project_id": "synthetic",
        "source_hashes": {"board.kicad_sch": "a" * 64},
        "netlist_sha256": "b" * 64,
        "kicad_version": "10.0.5",
        "toolchain_image": "synthetic",
        "coverage": "PARTIAL",
        "issue": "Synthetic partial inventory",
    }


@pytest.mark.parametrize("field", ["pin_states", "pin_metadata"])
def test_case_aliases_cannot_be_deserialized(field: str) -> None:
    data = _data() | {"pin_states": {"J1.1": {}}}
    data[field] = {"J1.1": {}, "j1.1": {}}
    if field == "pin_metadata":
        data["pin_states"] = {"J1.1": {}}
        data["pin_metadata_coverage"] = "PARTIAL"
    with pytest.raises(ValidationError, match="unique ignoring case"):
        DesignLintConnectivitySnapshot.model_validate(data)


def test_distinct_pin_identities_remain_valid() -> None:
    snapshot = DesignLintConnectivitySnapshot.model_validate(
        _data() | {"pin_states": {"J1.1": {}, "J1.2": {}}}
    )
    assert len(snapshot.pin_states) == 2


def test_capture_reports_native_case_conflict_as_partial() -> None:
    observed = NetlistContract(
        components={"J1": ComponentContract(value="Synthetic", footprint="Synthetic:Header")},
        nets={"A": ("J1.1",), "B": ("j1.1",)},
        component_pin_numbers={"J1": ("1",)},
        complete_symbol_inventories=("J1",),
    )
    snapshot = capture_connectivity_snapshot(
        "synthetic", observed, {"board.kicad_sch": "a" * 64}, "b" * 64, "10.0.5", "synthetic"
    )
    assert snapshot.coverage == "PARTIAL"
    assert not snapshot.pin_states
