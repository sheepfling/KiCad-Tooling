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
