"""Logical pad groups cannot establish isolation of stacked physical pads."""

import pytest

from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from tests.design_lint_fixtures.pcb_return_paths import checks_for, domain, endpoint, pad, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize("positions", ((), ((0, 0), (100, 0))))
@pytest.mark.parametrize("shared", (False, True))
def test_ambiguous_physical_pad_withholds_isolation(
    positions: tuple[tuple[int, int], ...], shared: bool
) -> None:
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic isolated returns",
        domains=(
            domain("a", endpoints=(endpoint("J1.7", "RETURN"), endpoint("J2.7", "RETURN"))),
            domain("b", endpoints=(endpoint("J3.7", "RETURN"), endpoint("J4.7", "RETURN"))),
        ),
    )
    first = ("J1.7", "J2.7")
    second = ("J3.7", "J4.7")
    if shared:
        first = second = first + second
    evidence = snapshot(
        (
            pad("J1.7", "RETURN", connected=first, positions_nm=positions),
            pad("J2.7", "RETURN", connected=first),
            pad("J3.7", "RETURN", connected=second),
            pad("J4.7", "RETURN", connected=second),
        )
    )
    result = checks_for(requirement, evidence)
    isolation = result["pcb-return-paths/isolation/a/b"]
    assert isolation.status == "NOT_RUN"
    assert "unambiguous" in isolation.detail
    assert result["pcb-return-paths/a/connectivity"].status == "NOT_RUN"


def test_distinct_verified_physical_pads_allow_isolation_check() -> None:
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic isolated returns",
        domains=(
            domain("a", endpoints=(endpoint("J1.7", "RETURN"), endpoint("J2.7", "RETURN"))),
            domain("b", endpoints=(endpoint("J3.7", "RETURN"), endpoint("J4.7", "RETURN"))),
        ),
    )
    first, second = ("J1.7", "J2.7"), ("J3.7", "J4.7")
    evidence = snapshot(
        (
            *(pad(pin, "RETURN", connected=first) for pin in first),
            *(pad(pin, "RETURN", connected=second) for pin in second),
        )
    )
    assert checks_for(requirement, evidence)["pcb-return-paths/isolation/a/b"].status == "PASS"


def test_ambiguous_intermediate_net_tie_withholds_isolation() -> None:
    from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbNetTieObservation
    from tests.design_lint_fixtures.pcb_return_paths import NET_TIE

    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic isolated returns",
        require_declared_bonds=True,
        domains=(
            domain("a", endpoints=(endpoint("J1.7", "A"), endpoint("J2.7", "A"))),
            domain("b", endpoints=(endpoint("J3.7", "B"), endpoint("J4.7", "B"))),
        ),
    )
    first = ("J1.7", "J2.7", "NT1.1")
    second = ("J3.7", "J4.7", "NT1.2")
    evidence = snapshot(
        (
            pad("J1.7", "A", connected=first),
            pad("J2.7", "A", connected=first),
            pad("NT1.1", "A", connected=first, footprint=NET_TIE, positions_nm=((0, 0), (1, 0))),
            pad("J3.7", "B", connected=second),
            pad("J4.7", "B", connected=second),
            pad("NT1.2", "B", connected=second, footprint=NET_TIE),
        ),
        ties=(
            PcbNetTieObservation(
                reference="NT1", footprint=NET_TIE, dnp=False, pad_groups=(("NT1.1", "NT1.2"),)
            ),
        ),
    )
    assert checks_for(requirement, evidence)["pcb-return-paths/isolation/a/b"].status == "NOT_RUN"


def test_ambiguous_bond_inventory_is_not_certified() -> None:
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic return", require_declared_bonds=True, domains=(domain(),)
    )
    evidence = snapshot(
        (
            pad("J1.7", connected=("J1.7", "J2.7"), positions_nm=((0, 0), (1, 0))),
            pad("J2.7", connected=("J1.7", "J2.7")),
        )
    )
    result = checks_for(requirement, evidence)["pcb-return-paths/pwm-return/bond-inventory"]
    assert result.status == "NOT_RUN"


def test_coincident_physical_pads_do_not_prove_return_connectivity() -> None:
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic coincident physical pads",
        domains=(domain(),),
        require_declared_bonds=True,
    )
    group = ("J1.7", "J2.7")
    evidence = snapshot(
        (
            pad("J1.7", connected=group, physical_count=2),
            pad("J2.7", connected=group, physical_count=1),
        )
    )
    checks = checks_for(requirement, evidence)
    assert checks["pcb-return-paths/pwm-return/connectivity"].status == "NOT_RUN"
    assert checks["pcb-return-paths/pwm-return/bond-inventory"].status == "NOT_RUN"
    control = evidence.model_copy(
        update={
            "pads": (evidence.pads[0].model_copy(update={"physical_count": 1}), evidence.pads[1])
        }
    )
    assert (
        checks_for(requirement, control)["pcb-return-paths/pwm-return/connectivity"].status
        == "PASS"
    )
