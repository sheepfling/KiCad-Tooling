"""Reviewed bond pads require matching schematic and PCB net evidence."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.electrical_pcb_return_contract_assignments import (
    pcb_return_authored_pin_net_assignments,
)
from kicad_tooling.hwrepo.models import PcbNetTieObservation
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.pcb_return_path_models import (
    PcbReturnBondRequirement,
    PcbReturnPathsAnalysis,
)
from kicad_tooling.hwrepo.pcb_return_schematic_checks import (
    pcb_return_schematic_checks,
    requires_return_schematic,
)
from tests.design_lint_fixtures.pcb_return_paths import (
    NET_TIE,
    checks_for,
    domain,
    endpoint,
    pad,
    snapshot,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


def _bond(nets: dict[str, str]) -> PcbReturnBondRequirement:
    return PcbReturnBondRequirement(
        reference="NT1", footprint=NET_TIE, pad_groups=(("NT1.1", "NT1.2"),), schematic_nets=nets
    )


def _spec() -> PcbReturnPathsAnalysis:
    return PcbReturnPathsAnalysis(
        basis="Synthetic reviewed bond",
        domains=(
            domain(
                topology="bonded",
                endpoints=(endpoint("J1.7", "A"), endpoint("J2.7", "B")),
                bonds=(_bond({"NT1.1": "A", "NT1.2": "B"}),),
            ),
        ),
    )


@pytest.mark.parametrize("fault", (False, True))
def test_bond_schematic_and_board_assignment(fault: bool) -> None:
    spec = _spec()
    assert requires_return_schematic(spec)
    observed = NetlistContract(
        components={"NT1": ComponentContract(value="Tie", footprint=NET_TIE)},
        component_pin_numbers={"NT1": ("1", "2")},
        complete_symbol_inventories=("NT1",),
        nets={"A": ("NT1.1",), "WRONG" if fault else "B": ("NT1.2",)},
    )
    checks = {row.id: row.status for row in pcb_return_schematic_checks(spec, observed)}
    assert checks["pcb-return-paths/pwm-return/bond-schematic/NT1.1"] == "PASS"
    assert checks["pcb-return-paths/pwm-return/bond-schematic/NT1.2"] == (
        "FAIL" if fault else "PASS"
    )
    evidence = snapshot(
        (
            pad("J1.7", "A"),
            pad("J2.7", "B"),
            pad("NT1.1", "A", footprint=NET_TIE),
            pad("NT1.2", "WRONG" if fault else "B", footprint=NET_TIE),
        ),
        ties=(
            PcbNetTieObservation(
                reference="NT1", footprint=NET_TIE, dnp=False, pad_groups=(("NT1.1", "NT1.2"),)
            ),
        ),
    )
    board_checks = checks_for(spec, evidence)
    assert board_checks["pcb-return-paths/pwm-return/bond-net/NT1.2"].status == (
        "FAIL" if fault else "PASS"
    )
    assert board_checks["pcb-return-paths/pwm-return/bond/NT1"].status == (
        "FAIL" if fault else "PASS"
    )


def test_partial_bond_map_rejected() -> None:
    with pytest.raises(ValidationError, match="cover exactly"):
        _bond({"NT1.1": "A"})


def test_bond_mapping_participates_in_authored_consistency() -> None:
    assignments = pcb_return_authored_pin_net_assignments(_spec())
    assert {(item.pin, item.net) for item in assignments} == {("NT1.1", "A"), ("NT1.2", "B")}


def test_unmapped_bond_does_not_request_schematic() -> None:
    spec = PcbReturnPathsAnalysis(
        basis="Synthetic PCB-only bond",
        domains=(
            domain(
                topology="bonded",
                endpoints=(endpoint("J1.7", "A"), endpoint("J2.7", "B")),
                bonds=(_bond({}),),
            ),
        ),
    )
    assert not requires_return_schematic(spec)
    assert pcb_return_schematic_checks(spec, None) == ()


def test_bond_mapping_must_bridge_distinct_nets() -> None:
    with pytest.raises(ValidationError, match="distinct nets"):
        _bond({"NT1.1": "A", "NT1.2": "A"})


@pytest.mark.parametrize(
    ("contacts", "expected"),
    ((None, "NOT_RUN"), ((), "FAIL"), ((("NT1.1", "NT1.2"),), "PASS")),
)
def test_direct_bond_pad_contact(
    contacts: tuple[tuple[str, str], ...] | None, expected: str
) -> None:
    bond = _bond({"NT1.1": "A", "NT1.2": "B"}).model_copy(
        update={"require_direct_pad_contact": True}
    )
    spec = PcbReturnPathsAnalysis(
        basis="Synthetic direct pad contact",
        domains=(
            domain(
                topology="bonded",
                endpoints=(endpoint("J1.7", "A"), endpoint("J2.7", "B")),
                bonds=(bond,),
            ),
        ),
    )
    evidence = snapshot(
        (
            pad("J1.7", "A", connected=("J1.7", "NT1.1")),
            pad("NT1.1", "A", footprint=NET_TIE, connected=("J1.7", "NT1.1")),
            pad("J2.7", "B", connected=("J2.7", "NT1.2")),
            pad("NT1.2", "B", footprint=NET_TIE, connected=("J2.7", "NT1.2")),
        ),
        ties=(
            PcbNetTieObservation(
                reference="NT1",
                footprint=NET_TIE,
                dnp=False,
                pad_groups=bond.pad_groups,
                direct_pad_contacts=contacts,
            ),
        ),
    )
    checks = checks_for(spec, evidence)
    assert checks["pcb-return-paths/pwm-return/bond-contact/NT1"].status == expected
    assert checks["pcb-return-paths/pwm-return/connectivity"].status == expected


@pytest.mark.parametrize(
    ("contacts", "expected"),
    ((None, "NOT_RUN"), ((), "NOT_RUN"), ((("NT1.1", "NT1.2"),), "FAIL")),
)
def test_isolation_respects_required_bond_contact(
    contacts: tuple[tuple[str, str], ...] | None, expected: str
) -> None:
    bond = _bond({"NT1.1": "A", "NT1.2": "B"}).model_copy(
        update={"require_direct_pad_contact": True}
    )
    spec = PcbReturnPathsAnalysis(
        basis="Synthetic independent domains",
        domains=(
            domain(
                "bonded",
                topology="bonded",
                endpoints=(endpoint("J1.7", "A"), endpoint("J2.7", "B")),
                bonds=(bond,),
            ),
            domain("other", endpoints=(endpoint("J3.7", "C"), endpoint("J4.7", "C"))),
        ),
    )
    evidence = snapshot(
        (
            pad("J1.7", "A", connected=("J1.7", "NT1.1")),
            pad("NT1.1", "A", footprint=NET_TIE, connected=("J1.7", "NT1.1")),
            pad("J2.7", "B"),
            pad("NT1.2", "B", footprint=NET_TIE, connected=("NT1.2", "J3.7", "J4.7")),
            pad("J3.7", "B", connected=("NT1.2", "J3.7", "J4.7")),
            pad("J4.7", "B", connected=("NT1.2", "J3.7", "J4.7")),
        ),
        ties=(
            PcbNetTieObservation(
                reference="NT1",
                footprint=NET_TIE,
                dnp=False,
                pad_groups=bond.pad_groups,
                direct_pad_contacts=contacts,
            ),
        ),
    )
    # The second domain deliberately uses the same B copper. Its logical assignment
    # must match the native pad evidence to establish physical isolation.
    other = domain("other", endpoints=(endpoint("J3.7", "B"), endpoint("J4.7", "B")))
    spec = spec.model_copy(update={"domains": (spec.domains[0], other)})
    checks = checks_for(spec, evidence)
    assert checks["pcb-return-paths/isolation/bonded/other"].status == expected
