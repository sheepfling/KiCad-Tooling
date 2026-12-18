"""Mapped power paths require copper only between component terminals."""

import pytest

from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from kicad_tooling.hwrepo.power_path_copper import power_copper_requested, power_path_copper_checks
from kicad_tooling.hwrepo.power_path_models import PowerPathMap, power_path_map_sha256
from tests.design_lint_fixtures.pcb_return_paths import BOARD, IMAGE, PROBE, VERSION, pad
from tests.design_lint_fixtures.power_paths import power_path_map, power_path_netlist
from tests.power_copper_snapshot_support import power_copper_snapshot as snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint, pytest.mark.pcb_lint]


def _mapping(two_elements: bool = False) -> PowerPathMap:
    mapping = power_path_map(two_elements=two_elements)
    path = mapping.paths[0].model_copy(update={"require_pcb_copper": True})
    return mapping.model_copy(update={"paths": (path,)})


def _pads():
    return (
        pad("J1.1", "VIN", connected=("J1.1", "FB1.1"), footprint="Synthetic:Conn2"),
        pad("FB1.1", "VIN", connected=("J1.1", "FB1.1"), footprint="Synthetic:0603"),
        pad("FB1.2", "VLOAD", connected=("FB1.2", "U1.3"), footprint="Synthetic:0603"),
        pad("U1.3", "VLOAD", connected=("FB1.2", "U1.3"), footprint="Synthetic:QFN"),
    )


def _checks(
    mapping: PowerPathMap,
    observed: NetlistContract | None,
    evidence: PcbConnectivitySnapshot | None,
    **overrides: str,
):
    return power_path_copper_checks(
        mapping,
        observed,
        evidence,
        board_sha256=overrides.get("board_sha256", BOARD),
        kicad_version=overrides.get("kicad_version", VERSION),
        image=overrides.get("image", IMAGE),
        probe_sha256=overrides.get("probe_sha256", PROBE),
    )


def test_copper_spans_do_not_join_across_component() -> None:
    rows = _checks(_mapping(), power_path_netlist(), snapshot(_pads()))
    assert [row.status for row in rows] == ["PASS", "PASS"]


def test_missing_copper_fails_even_with_correct_net_names() -> None:
    pads = tuple(item.model_copy(update={"connected_pads": (item.pad,)}) for item in _pads())
    rows = _checks(_mapping(), power_path_netlist(), snapshot(pads))
    assert [row.status for row in rows] == ["FAIL", "FAIL"]


@pytest.mark.parametrize(
    "override",
    [
        {"board_sha256": "d" * 64},
        {"kicad_version": "10.0.0"},
        {"image": "registry.example/ki:10.0.0@sha256:" + "d" * 64},
        {"probe_sha256": "d" * 64},
    ],
)
def test_stale_evidence_never_passes(override: dict[str, str]) -> None:
    rows = _checks(_mapping(), power_path_netlist(), snapshot(_pads()), **override)
    assert [row.status for row in rows] == ["NOT_RUN"]


def test_stacked_pad_cannot_prove_copper() -> None:
    pads = list(_pads())
    pads[1] = pads[1].model_copy(update={"positions_nm": ((0, 0), (1, 1)), "physical_count": 2})
    rows = _checks(_mapping(), power_path_netlist(), snapshot(tuple(pads)))
    assert [row.status for row in rows] == ["NOT_RUN", "PASS"]


def test_wrong_footprint_and_dnp_fail() -> None:
    pads = list(_pads())
    pads[0] = pads[0].model_copy(update={"dnp": True})
    pads[3] = pads[3].model_copy(update={"footprint": "Synthetic:Other"})
    rows = _checks(_mapping(), power_path_netlist(), snapshot(tuple(pads)))
    assert [row.status for row in rows] == ["FAIL", "FAIL"]


def test_schematic_mismatch_prevents_copper_pass() -> None:
    rows = _checks(_mapping(), power_path_netlist(fault="open-source"), snapshot(_pads()))
    assert [row.status for row in rows] == ["FAIL"]
    assert rows[0].id.endswith("/schematic")


def test_opt_in_and_digest() -> None:
    original = power_path_map()
    assert not power_copper_requested(original)
    assert power_copper_requested(_mapping())
    assert power_path_map_sha256(original) != power_path_map_sha256(_mapping())
    assert _checks(original, None, None) == ()


def test_multistage_path_checks_intermediate_copper() -> None:
    mapping = _mapping(two_elements=True)
    pads = (
        pad("J1.1", "VIN", connected=("J1.1", "FB1.1"), footprint="Synthetic:Conn2"),
        pad("FB1.1", "VIN", connected=("J1.1", "FB1.1"), footprint="Synthetic:0603"),
        pad("FB1.2", "VPROTECTED", footprint="Synthetic:0603"),
        pad("F1.1", "VPROTECTED", footprint="Synthetic:1206"),
        pad("F1.2", "VLOAD", connected=("F1.2", "U1.3"), footprint="Synthetic:1206"),
        pad("U1.3", "VLOAD", connected=("F1.2", "U1.3"), footprint="Synthetic:QFN"),
    )
    rows = _checks(mapping, power_path_netlist(two_elements=True), snapshot(pads))
    assert [row.status for row in rows] == ["PASS", "FAIL", "PASS"]


@pytest.mark.parametrize("has_electrical", [False, True])
def test_copper_policy_requires_electrical_analysis(has_electrical: bool) -> None:
    from pydantic import ValidationError

    from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
    from kicad_tooling.hwrepo.project_models import (
        IgnoredChecks,
        PcbValidationContract,
        ProjectKind,
        ProjectTestContract,
    )

    validation = PcbValidationContract(
        kind=ProjectKind.PCB,
        components={},
        nets={},
        expected_ignored_checks=IgnoredChecks(erc=(), drc=()),
    )
    data = {
        "validation": validation,
        "design_lint": DesignLintPolicy(power_path_map=_mapping()),
        "electrical": "tests/electrical.json" if has_electrical else None,
    }
    if has_electrical:
        assert ProjectTestContract.model_validate(data).electrical is not None
    else:
        with pytest.raises(ValidationError, match="need a PCB project and electrical analysis"):
            ProjectTestContract.model_validate(data)


@pytest.mark.parametrize("version", ["2", "3", "17"])
def test_older_snapshot_schemas_cannot_prove_power_copper(version: str) -> None:
    evidence = snapshot(_pads()).model_copy(update={"schema_version": version})
    rows = _checks(_mapping(), power_path_netlist(), evidence)
    assert [row.status for row in rows] == ["NOT_RUN"]
