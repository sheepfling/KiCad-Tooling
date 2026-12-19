"""A wrong mapped bond net must not establish return connectivity."""

import pytest

from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbNetTieObservation
from kicad_tooling.hwrepo.pcb_return_path_models import (
    PcbReturnBondRequirement,
    PcbReturnPathsAnalysis,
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


@pytest.mark.parametrize("fault", (False, True))
def test_mapped_bond_net_gates_connectivity(fault: bool) -> None:
    bond = PcbReturnBondRequirement(
        reference="NT1",
        footprint=NET_TIE,
        pad_groups=(("NT1.1", "NT1.2"),),
        schematic_nets={"NT1.1": "A", "NT1.2": "B"},
    )
    spec = PcbReturnPathsAnalysis(
        basis="Synthetic",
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
            pad("J2.7", "B", connected=("J2.7",) if fault else ("J2.7", "NT1.2")),
            pad(
                "NT1.2",
                "WRONG" if fault else "B",
                footprint=NET_TIE,
                connected=("NT1.2",) if fault else ("J2.7", "NT1.2"),
            ),
        ),
        ties=(
            PcbNetTieObservation(
                reference="NT1", footprint=NET_TIE, dnp=False, pad_groups=bond.pad_groups
            ),
        ),
    )
    checks = checks_for(spec, evidence)
    assert checks["pcb-return-paths/pwm-return/bond/NT1"].status == ("FAIL" if fault else "PASS")
    assert checks["pcb-return-paths/pwm-return/connectivity"].status == (
        "FAIL" if fault else "PASS"
    )
