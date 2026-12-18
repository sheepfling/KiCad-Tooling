"""A partially contacting net tie can still short independent return domains."""

import pytest
from pydantic import ValidationError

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


@pytest.mark.parametrize(
    ("contacts", "expected"),
    ((None, "NOT_RUN"), ((), "NOT_RUN"), ((("NT1.1", "NT1.2"),), "FAIL")),
)
def test_partial_contact_can_short_separate_domains(
    contacts: tuple[tuple[str, str], ...] | None, expected: str
) -> None:
    group = (("NT1.1", "NT1.2", "NT1.3"),)
    bond = PcbReturnBondRequirement(
        reference="NT1", footprint=NET_TIE, pad_groups=group, require_direct_pad_contact=True
    )
    spec = PcbReturnPathsAnalysis(
        basis="Synthetic three-pad tie",
        domains=(
            domain(
                "bonded",
                topology="bonded",
                endpoints=(endpoint("J1.7", "A"), endpoint("J2.7", "C")),
                bonds=(bond,),
            ),
            domain("isolated", endpoints=(endpoint("J3.7", "B"), endpoint("J4.7", "B"))),
        ),
    )
    a, b, c = ("J1.7", "NT1.1"), ("J3.7", "J4.7", "NT1.2"), ("J2.7", "NT1.3")
    evidence = snapshot(
        (
            pad("J1.7", "A", connected=a),
            pad("NT1.1", "A", connected=a, footprint=NET_TIE),
            pad("J3.7", "B", connected=b),
            pad("J4.7", "B", connected=b),
            pad("NT1.2", "B", connected=b, footprint=NET_TIE),
            pad("J2.7", "C", connected=c),
            pad("NT1.3", "C", connected=c, footprint=NET_TIE),
        ),
        ties=(
            PcbNetTieObservation(
                reference="NT1",
                footprint=NET_TIE,
                dnp=False,
                pad_groups=group,
                direct_pad_contacts=contacts,
            ),
        ),
    )
    checks = checks_for(spec, evidence)
    assert checks["pcb-return-paths/bonded/bond-contact/NT1"].status == (
        "NOT_RUN" if contacts is None else "FAIL"
    )
    assert checks["pcb-return-paths/isolation/bonded/isolated"].status == expected


def test_contact_cannot_cross_declared_native_groups() -> None:
    with pytest.raises(ValidationError, match="one declared group"):
        PcbNetTieObservation(
            reference="NT1",
            footprint=NET_TIE,
            dnp=False,
            pad_groups=(("NT1.1", "NT1.2"), ("NT1.3", "NT1.4")),
            direct_pad_contacts=(("NT1.1", "NT1.3"),),
        )
