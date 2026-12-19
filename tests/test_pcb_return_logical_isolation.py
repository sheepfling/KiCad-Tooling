"""Separate return domains require logical separation as well as copper isolation."""

import pytest

from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from tests.design_lint_fixtures.pcb_return_paths import checks_for, domain, endpoint, pad, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize("shared", (False, True))
def test_logical_net_separation_is_independent_of_copper(shared: bool) -> None:
    right_net = "A" if shared else "B"
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic isolated returns",
        domains=(
            domain("a", endpoints=(endpoint("J1.7", "A"), endpoint("J2.7", "A"))),
            domain("b", endpoints=(endpoint("J3.7", right_net), endpoint("J4.7", right_net))),
        ),
    )
    first, second = ("J1.7", "J2.7"), ("J3.7", "J4.7")
    evidence = snapshot(
        (
            *(pad(pin, "A", connected=first) for pin in first),
            *(pad(pin, right_net, connected=second) for pin in second),
        )
    )
    result = checks_for(requirement, evidence)
    assert result["pcb-return-paths/isolation/a/b"].status == "PASS"
    logical = result["pcb-return-paths/logical-isolation/a/b"]
    assert logical.status == ("FAIL" if shared else "PASS")
    if shared:
        assert "A" in logical.detail
    stale = evidence.model_copy(update={"zones_refilled": False})
    assert (
        checks_for(requirement, stale)["pcb-return-paths/logical-isolation/a/b"].status == "NOT_RUN"
    )


def test_wrong_endpoint_assignment_preserves_witnessed_collision() -> None:
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic isolated returns",
        domains=(
            domain("a", endpoints=(endpoint("J1.7", "A"), endpoint("J2.7", "A"))),
            domain("b", endpoints=(endpoint("J3.7", "B"), endpoint("J4.7", "B"))),
        ),
    )
    evidence = snapshot((pad("J1.7", "A"), pad("J2.7", "A"), pad("J3.7", "B"), pad("J4.7", "A")))
    logical = checks_for(requirement, evidence)["pcb-return-paths/logical-isolation/a/b"]
    assert logical.status == "FAIL" and "A" in logical.detail
    incomplete = snapshot((pad("J1.7", "A"), pad("J2.7", "A"), pad("J3.7", "B")))
    assert (
        checks_for(requirement, incomplete)["pcb-return-paths/logical-isolation/a/b"].status
        == "NOT_RUN"
    )


def test_case_distinct_native_nets_cannot_define_direct_domain() -> None:
    with pytest.raises(ValueError, match="one common net"):
        domain("a", endpoints=(endpoint("J1.7", "RETURN"), endpoint("J2.7", "return")))


def test_case_distinct_native_nets_remain_logically_isolated() -> None:
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic case-sensitive nets",
        domains=(
            domain("a", endpoints=(endpoint("J1.7", "RETURN"), endpoint("J2.7", "RETURN"))),
            domain("b", endpoints=(endpoint("J3.7", "return"), endpoint("J4.7", "return"))),
        ),
    )
    evidence = snapshot(
        (pad("J1.7", "RETURN"), pad("J2.7", "RETURN"), pad("J3.7", "return"), pad("J4.7", "return"))
    )
    assert (
        checks_for(requirement, evidence)["pcb-return-paths/logical-isolation/a/b"].status == "PASS"
    )
