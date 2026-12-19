"""Explicit return mappings must match fitted native schematic assignments."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.pcb_return_path_models import (
    PcbReturnDomainRequirement,
    PcbReturnEndpointRequirement,
    PcbReturnPathsAnalysis,
)
from kicad_tooling.hwrepo.pcb_return_schematic_checks import (
    pcb_return_schematic_checks,
    requires_return_schematic,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.return_path_lint, pytest.mark.pcb_lint]


def _spec(mapped: bool = True) -> PcbReturnPathsAnalysis:
    return PcbReturnPathsAnalysis(
        basis="Synthetic reviewed return",
        domains=(
            PcbReturnDomainRequirement(
                id="return",
                basis="Synthetic connector pinout",
                topology="direct",
                endpoints=tuple(
                    PcbReturnEndpointRequirement(
                        pad=f"J{n}.7",
                        schematic_pin=f"J{n}.2" if mapped else None,
                        net="RETURN",
                        footprint="Synthetic:Port",
                    )
                    for n in (1, 2)
                ),
            ),
        ),
    )


def _observed(**updates: object) -> NetlistContract:
    return NetlistContract.model_validate(
        {
            "components": {
                f"J{n}": ComponentContract(value="Port", footprint="Synthetic:Port") for n in (1, 2)
            },
            "component_pin_numbers": {"J1": ("2",), "J2": ("2",)},
            "complete_symbol_inventories": ("J1", "J2"),
            "nets": {"RETURN": ("J1.2", "J2.2")},
            **updates,
        }
    )


@pytest.mark.parametrize(
    ("updates", "expected"),
    (
        ({}, "PASS"),
        ({"nets": {"RETURN": ("J1.2",), "OTHER": ("J2.2",)}}, "FAIL"),
        ({"nets": {"RETURN": ("J1.2",)}}, "FAIL"),
        ({"dnp_components": ("J2",)}, "FAIL"),
        ({"component_pin_numbers": {"J1": ("2",)}}, "FAIL"),
        ({"unconnected_nets": {"unconnected-(J2-2)": ("J2.2",)}}, "FAIL"),
        ({"nets": {"RETURN": ("J1.2", "J2.2"), "OTHER": ("J2.2",)}}, "FAIL"),
        ({"nets": {"RETURN": ("J1.2", "J2.2", "J2.2")}}, "FAIL"),
        ({"pin_electrical_types": {"J2.2": "no_connect"}}, "FAIL"),
        ({"pin_functions": {"j2.2": "RETURN"}}, "FAIL"),
    ),
)
def test_mapped_return_assignments(updates: dict[str, object], expected: str) -> None:
    checks = pcb_return_schematic_checks(_spec(), _observed(**updates))
    by_id = {check.id: check.status for check in checks}
    assert by_id["pcb-return-paths/return/schematic/J1.7"] == "PASS"
    assert by_id["pcb-return-paths/return/schematic/J2.7"] == expected


def test_missing_capture_and_unmapped_contract() -> None:
    assert requires_return_schematic(_spec())
    assert pcb_return_schematic_checks(_spec(), None)[0].status == "NOT_RUN"
    assert not requires_return_schematic(_spec(False))
    assert pcb_return_schematic_checks(_spec(False), None) == ()


def test_mapped_return_footprint_must_match_schematic() -> None:
    observed = _observed(
        components={
            "J1": ComponentContract(value="Port", footprint="Synthetic:Port"),
            "J2": ComponentContract(value="Port", footprint="Synthetic:Other"),
        }
    )
    checks = {check.id: check.status for check in pcb_return_schematic_checks(_spec(), observed)}
    assert checks["pcb-return-paths/return/schematic/J2.7"] == "PASS"
    assert checks["pcb-return-paths/return/schematic-footprint/J1.7"] == "PASS"
    assert checks["pcb-return-paths/return/schematic-footprint/J2.7"] == "FAIL"


def test_fallback_inventory_cannot_prove_mapped_pin() -> None:
    checks = {
        check.id: check.status
        for check in pcb_return_schematic_checks(
            _spec(), _observed(complete_symbol_inventories=("J1",))
        )
    }
    assert checks["pcb-return-paths/return/schematic/J1.7"] == "PASS"
    assert checks["pcb-return-paths/return/schematic/J2.7"] == "NOT_RUN"


def test_reused_schematic_pin_cannot_prove_two_pads() -> None:
    with pytest.raises(ValidationError, match="only one endpoint"):
        PcbReturnPathsAnalysis(
            basis="Synthetic return",
            domains=(
                PcbReturnDomainRequirement(
                    id="return",
                    basis="Synthetic pinout",
                    topology="direct",
                    endpoints=tuple(
                        PcbReturnEndpointRequirement(
                            pad=f"J1.{number}",
                            schematic_pin="J1.7",
                            net="RETURN",
                            footprint="Synthetic:Port",
                        )
                        for number in (1, 2)
                    ),
                ),
            ),
        )


@pytest.mark.parametrize(
    ("updates", "expected"),
    (
        (
            {
                "component_pin_numbers": {"J1": ("2",)},
                "complete_symbol_inventories": ("J1",),
                "nets": {"RETURN": ("J1.2",)},
            },
            "NOT_RUN",
        ),
        (
            {
                "complete_symbol_inventories": ("J1",),
                "nets": {"RETURN": ("J1.2",), "OTHER": ("J2.2",)},
            },
            "FAIL",
        ),
        (
            {
                "complete_symbol_inventories": ("J1",),
                "unconnected_nets": {"unconnected-(J2-2)": ("J2.2",)},
            },
            "FAIL",
        ),
        ({"complete_symbol_inventories": ("J1",), "dnp_components": ("J2",)}, "FAIL"),
    ),
)
def test_incomplete_inventory_preserves_known_faults(
    updates: dict[str, object], expected: str
) -> None:
    checks = {
        check.id: check.status
        for check in pcb_return_schematic_checks(_spec(), _observed(**updates))
    }
    assert checks["pcb-return-paths/return/schematic/J2.7"] == expected
