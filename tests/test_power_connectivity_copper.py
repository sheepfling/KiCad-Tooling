"""Direct power rails require shared copper for their declared source/load groups."""

from typing import Literal

import pytest

from kicad_tooling.hwrepo.power_connectivity_copper import (
    direct_power_copper_checks,
    direct_power_copper_requested,
)
from tests.design_lint_fixtures.pcb_return_paths import pad
from tests.electrical_power_connectivity_support import (
    power_connectivity_netlist,
    power_connectivity_requirement,
)
from tests.power_copper_snapshot_support import power_copper_snapshot as snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint, pytest.mark.pcb_lint]


def _spec(selection: Literal["all", "any"] = "all"):
    spec = power_connectivity_requirement(source_selection=selection)
    return spec.model_copy(
        update={"rails": (spec.rails[0].model_copy(update={"require_pcb_copper": True}),)}
    )


def _pads(*, split: bool = False):
    refs = (
        ("J40.1", "Connector_BarrelJack:BarrelJack_Horizontal"),
        ("J41.1", "Connector_Generic:Conn_01x02"),
        ("U40.1", "Package_SO:SOIC-8"),
        ("U41.1", "Package_SOT:SOT-23-5"),
    )
    connected = tuple(ref for ref, _ in refs)
    return tuple(
        pad(
            ref,
            "VIN_IN",
            footprint=fp,
            connected=(
                ("J41.1",) if ref == "J41.1" else tuple(r for r in connected if r != "J41.1")
            )
            if split
            else connected,
        )
        for ref, fp in refs
    )


@pytest.mark.parametrize(
    ("selection", "split", "expected"),
    [
        ("all", False, "PASS"),
        ("all", True, "FAIL"),
        ("any", True, "PASS"),
    ],
)
def test_direct_rail_copper_alternatives(
    selection: Literal["all", "any"], split: bool, expected: str
) -> None:
    rows = direct_power_copper_checks(
        _spec(selection),
        power_connectivity_netlist(),
        snapshot(_pads(split=split)),
        evidence_valid=True,
    )
    assert [row.status for row in rows] == [expected]


def test_different_load_islands_cannot_use_different_alternatives() -> None:
    pads = list(_pads())
    groups = (("J40.1", "U40.1"), ("J41.1", "U41.1"))
    for i, item in enumerate(pads):
        group = next(group for group in groups if item.pad in group)
        pads[i] = item.model_copy(update={"connected_pads": group})
    rows = direct_power_copper_checks(
        _spec("any"), power_connectivity_netlist(), snapshot(tuple(pads)), evidence_valid=True
    )
    assert rows[0].status == "FAIL"


@pytest.mark.parametrize("valid", [False, True])
def test_missing_or_unbound_evidence_cannot_pass(valid: bool) -> None:
    rows = direct_power_copper_checks(
        _spec(),
        power_connectivity_netlist(),
        None if valid else snapshot(_pads()),
        evidence_valid=valid,
    )
    assert rows[0].status == "NOT_RUN"


def test_dnp_and_stacked_pads_cannot_prove_rail() -> None:
    pads = list(_pads())
    pads[0] = pads[0].model_copy(update={"dnp": True})
    rows = direct_power_copper_checks(
        _spec(), power_connectivity_netlist(), snapshot(tuple(pads)), evidence_valid=True
    )
    assert rows[0].status == "FAIL"
    pads = list(_pads())
    pads[0] = pads[0].model_copy(update={"positions_nm": ((0, 0), (1, 1)), "physical_count": 2})
    rows = direct_power_copper_checks(
        _spec(), power_connectivity_netlist(), snapshot(tuple(pads)), evidence_valid=True
    )
    assert rows[0].status == "NOT_RUN"


def test_direct_copper_is_opt_in() -> None:
    spec = power_connectivity_requirement()
    assert not direct_power_copper_requested(spec)
    assert direct_power_copper_requested(_spec())
    assert direct_power_copper_checks(spec, None, None, evidence_valid=False) == ()


def test_failure_identifies_the_unproven_endpoint() -> None:
    pads = list(_pads())
    pads[0] = pads[0].model_copy(update={"dnp": True})
    rows = direct_power_copper_checks(
        _spec(), power_connectivity_netlist(), snapshot(tuple(pads)), evidence_valid=True
    )
    assert "J40.1" in rows[0].detail or "J40" in rows[0].detail


def test_unused_ambiguous_alternative_does_not_hide_verified_source() -> None:
    pads = list(_pads(split=True))
    pads[1] = pads[1].model_copy(update={"positions_nm": ((0, 0), (1, 1)), "physical_count": 2})
    rows = direct_power_copper_checks(
        _spec("any"), power_connectivity_netlist(), snapshot(tuple(pads)), evidence_valid=True
    )
    assert rows[0].status == "PASS"


def test_known_open_loads_fail_even_with_ambiguous_source() -> None:
    pads = list(_pads())
    groups = (("J40.1", "J41.1", "U40.1"), ("U41.1",))
    for i, item in enumerate(pads):
        group = next(group for group in groups if item.pad in group)
        pads[i] = item.model_copy(update={"connected_pads": group})
    pads[0] = pads[0].model_copy(update={"positions_nm": ((0, 0), (1, 1)), "physical_count": 2})
    rows = direct_power_copper_checks(
        _spec("any"), power_connectivity_netlist(), snapshot(tuple(pads)), evidence_valid=True
    )
    assert rows[0].status == "FAIL"


def test_invalid_alternative_cannot_make_open_loads_uncertain() -> None:
    pads = list(_pads())
    groups = (("J40.1", "U40.1"), ("J41.1", "U41.1"))
    for i, item in enumerate(pads):
        group = next(group for group in groups if item.pad in group)
        pads[i] = item.model_copy(update={"connected_pads": group})
    pads[0] = pads[0].model_copy(update={"positions_nm": ((0, 0), (1, 1)), "physical_count": 2})
    pads[1] = pads[1].model_copy(update={"dnp": True})
    rows = direct_power_copper_checks(
        _spec("any"), power_connectivity_netlist(), snapshot(tuple(pads)), evidence_valid=True
    )
    assert rows[0].status == "FAIL"


@pytest.mark.parametrize("version", ["2", "3", "17"])
def test_older_snapshot_schemas_cannot_prove_direct_copper(version: str) -> None:
    evidence = snapshot(_pads()).model_copy(update={"schema_version": version})
    from kicad_tooling.hwrepo.power_copper_evidence import power_copper_evidence_matches

    assert not power_copper_evidence_matches(
        evidence,
        board_sha256=evidence.board_sha256,
        kicad_version=evidence.kicad_version,
        image=evidence.image,
        probe_sha256=evidence.probe_sha256,
    )
