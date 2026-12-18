"""Stale PCB evidence cannot prove endpoint or bond identity."""

import pytest

from kicad_tooling.hwrepo.models import PcbNetTieObservation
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


@pytest.mark.parametrize("stale", (False, True))
def test_identity_checks_require_source_matched_evidence(stale: bool) -> None:
    bond = PcbReturnBondRequirement(
        reference="NT1", footprint=NET_TIE, pad_groups=(("NT1.1", "NT1.2"),)
    )
    spec = PcbReturnPathsAnalysis(
        basis="Synthetic reviewed bond",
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
            pad("J1.7", "A"),
            pad("J2.7", "B"),
            pad("NT1.1", "A", footprint=NET_TIE),
            pad("NT1.2", "B", footprint=NET_TIE),
        ),
        ties=(
            PcbNetTieObservation(
                reference="NT1", footprint=NET_TIE, dnp=False, pad_groups=bond.pad_groups
            ),
        ),
        zones_refilled=not stale,
    )
    checks = checks_for(spec, evidence)
    for key in ("pad/J1.7", "pad/J2.7", "bond/NT1"):
        assert checks[f"pcb-return-paths/pwm-return/{key}"].status == (
            "NOT_RUN" if stale else "PASS"
        )
    assert checks["pcb-return-paths/evidence/refilled-zones"].status == (
        "FAIL" if stale else "PASS"
    )
