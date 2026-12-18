"""Known shared return nets remain visible with incomplete endpoint inventories."""

import pytest

from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from tests.design_lint_fixtures.pcb_return_paths import checks_for, domain, endpoint, pad, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize("shared", (False, True))
@pytest.mark.parametrize("trusted", (False, True))
@pytest.mark.parametrize("identity_matches", (False, True))
def test_partial_logical_isolation(shared: bool, trusted: bool, identity_matches: bool) -> None:
    spec = PcbReturnPathsAnalysis(
        basis="Synthetic separate domains",
        domains=(
            domain("a", endpoints=(endpoint("J1.7", "A"), endpoint("J2.7", "A"))),
            domain("b", endpoints=(endpoint("J3.7", "B"), endpoint("J4.7", "B"))),
        ),
    )
    evidence = snapshot(
        (
            pad("J1.7", "A"),
            pad(
                "J3.7",
                "A" if shared else "B",
                footprint="Synthetic:DB9" if identity_matches else "Synthetic:Wrong",
            ),
        ),
        zones_refilled=trusted,
    )
    result = checks_for(spec, evidence)
    expected = "FAIL" if shared and trusted and identity_matches else "NOT_RUN"
    assert result["pcb-return-paths/logical-isolation/a/b"].status == expected


@pytest.mark.parametrize("trusted", (False, True))
@pytest.mark.parametrize("identity_matches", (False, True))
@pytest.mark.parametrize("connected", (False, True))
def test_partial_physical_short(trusted: bool, identity_matches: bool, connected: bool) -> None:
    spec = PcbReturnPathsAnalysis(
        basis="Synthetic separate domains",
        domains=(
            domain("a", endpoints=(endpoint("J1.7", "A"), endpoint("J2.7", "A"))),
            domain("b", endpoints=(endpoint("J3.7", "B"), endpoint("J4.7", "B"))),
        ),
    )
    pair = ("J1.7", "J3.7")
    evidence = snapshot(
        (
            pad("J1.7", "A", connected=pair if connected else None),
            pad(
                "J3.7",
                "A" if connected else "B",
                connected=pair if connected else None,
                footprint="Synthetic:DB9" if identity_matches else "Synthetic:Wrong",
            ),
        ),
        zones_refilled=trusted,
    )
    result = checks_for(spec, evidence)
    expected = "FAIL" if trusted and identity_matches and connected else "NOT_RUN"
    assert result["pcb-return-paths/isolation/a/b"].status == expected


def test_dnp_endpoint_cannot_witness_a_short() -> None:
    spec = PcbReturnPathsAnalysis(
        basis="Synthetic separate domains",
        domains=(
            domain("a", endpoints=(endpoint("J1.7", "A"), endpoint("J2.7", "A"))),
            domain("b", endpoints=(endpoint("J3.7", "B"), endpoint("J4.7", "B"))),
        ),
    )
    pair = ("J1.7", "J3.7")
    evidence = snapshot(
        (
            pad("J1.7", "A", connected=pair),
            pad("J3.7", "A", connected=pair, dnp=True),
        )
    )
    result = checks_for(spec, evidence)
    assert result["pcb-return-paths/logical-isolation/a/b"].status == "NOT_RUN"
    assert result["pcb-return-paths/isolation/a/b"].status == "NOT_RUN"
