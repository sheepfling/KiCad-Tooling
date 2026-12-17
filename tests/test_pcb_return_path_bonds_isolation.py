"""Synthetic bonded and isolated PCB return-path controls."""

import pytest
from pydantic import ValidationError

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


def test_declared_net_tie_bridges_separate_return_nets() -> None:
    bond = PcbReturnBondRequirement(
        reference="NT1",
        footprint=NET_TIE,
        pad_groups=(("NT1.1", "NT1.2"),),
    )
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic explicit return bond",
        domains=(
            domain(
                topology="bonded",
                endpoints=(endpoint("J1.7", "DGND_A"), endpoint("J2.7", "DGND_B")),
                bonds=(bond,),
            ),
        ),
    )
    evidence = snapshot(
        (
            pad("J1.7", "DGND_A", connected=("J1.7", "NT1.1")),
            pad("NT1.1", "DGND_A", footprint=NET_TIE, connected=("J1.7", "NT1.1")),
            pad("J2.7", "DGND_B", connected=("J2.7", "NT1.2")),
            pad("NT1.2", "DGND_B", footprint=NET_TIE, connected=("J2.7", "NT1.2")),
        ),
        ties=(
            PcbNetTieObservation(
                reference="NT1",
                footprint=NET_TIE,
                dnp=False,
                pad_groups=(("NT1.1", "NT1.2"),),
            ),
        ),
    )
    result = checks_for(requirement, evidence)
    assert result["pcb-return-paths/pwm-return/bond/NT1"].status == "PASS"
    assert result["pcb-return-paths/pwm-return/connectivity"].status == "PASS"

    dnp_tie = evidence.model_copy(
        update={"net_ties": (evidence.net_ties[0].model_copy(update={"dnp": True}),)}
    )
    dnp_result = checks_for(requirement, dnp_tie)
    assert dnp_result["pcb-return-paths/pwm-return/bond/NT1"].status == "FAIL"
    assert dnp_result["pcb-return-paths/pwm-return/connectivity"].status == "FAIL"


def test_separate_domains_are_allowed_but_unintended_bridge_is_reported() -> None:
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic intentionally isolated return domains",
        domains=(
            domain(
                "signal-return",
                endpoints=(endpoint("J1.7", "SIGNAL_GND"), endpoint("J3.7", "SIGNAL_GND")),
            ),
            domain(
                "isolated-return",
                endpoints=(endpoint("J2.7", "ISOLATED_GND"), endpoint("J4.7", "ISOLATED_GND")),
            ),
        ),
    )
    isolated = snapshot(
        (
            pad("J1.7", "SIGNAL_GND", connected=("J1.7", "J3.7")),
            pad("J3.7", "SIGNAL_GND", connected=("J1.7", "J3.7")),
            pad("J2.7", "ISOLATED_GND", connected=("J2.7", "J4.7")),
            pad("J4.7", "ISOLATED_GND", connected=("J2.7", "J4.7")),
        )
    )
    passed = checks_for(requirement, isolated)
    assert passed["pcb-return-paths/isolation/signal-return/isolated-return"].status == "PASS"

    tied = isolated.model_copy(
        update={
            "pads": (
                pad("J1.7", "SIGNAL_GND", connected=("J1.7", "J3.7", "NT1.1")),
                pad("J3.7", "SIGNAL_GND", connected=("J1.7", "J3.7", "NT1.1")),
                pad(
                    "NT1.1",
                    "SIGNAL_GND",
                    footprint=NET_TIE,
                    connected=("J1.7", "J3.7", "NT1.1"),
                ),
                pad("J2.7", "ISOLATED_GND", connected=("J2.7", "J4.7", "NT1.2")),
                pad("J4.7", "ISOLATED_GND", connected=("J2.7", "J4.7", "NT1.2")),
                pad(
                    "NT1.2",
                    "ISOLATED_GND",
                    footprint=NET_TIE,
                    connected=("J2.7", "J4.7", "NT1.2"),
                ),
            ),
            "net_ties": (
                PcbNetTieObservation(
                    reference="NT1",
                    footprint=NET_TIE,
                    dnp=False,
                    pad_groups=(("NT1.1", "NT1.2"),),
                ),
            ),
        }
    )
    failed = checks_for(requirement, tied)
    assert failed["pcb-return-paths/isolation/signal-return/isolated-return"].status == "FAIL"


def test_requirements_reject_ambiguous_direct_and_bonded_topologies() -> None:
    with pytest.raises(ValidationError, match="one common net"):
        domain(endpoints=(endpoint("J1.7", "GND_A"), endpoint("J2.7", "GND_B")))
    with pytest.raises(ValidationError, match="must declare exact net-tie groups"):
        domain(topology="bonded")


def test_missing_endpoint_cannot_establish_isolation() -> None:
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic isolation",
        domains=(
            domain("signal", endpoints=(endpoint("J1.7", "A"), endpoint("J2.7", "A"))),
            domain("isolated", endpoints=(endpoint("J3.7", "B"), endpoint("J4.7", "B"))),
        ),
    )
    evidence = snapshot(
        (
            pad("J1.7", "A"),
            pad("J2.7", "A"),
            pad("J3.7", "B"),
        )
    )
    result = checks_for(requirement, evidence)
    assert result["pcb-return-paths/isolated/pad/J4.7"].status == "FAIL"
    assert result["pcb-return-paths/isolation/signal/isolated"].status == "NOT_RUN"


def test_unverified_native_evidence_cannot_establish_isolation() -> None:
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic isolation",
        domains=(
            domain("signal", endpoints=(endpoint("J1.7", "A"), endpoint("J2.7", "A"))),
            domain("isolated", endpoints=(endpoint("J3.7", "B"), endpoint("J4.7", "B"))),
        ),
    )
    evidence = snapshot(
        (
            pad("J1.7", "A"),
            pad("J2.7", "A"),
            pad("J3.7", "B"),
            pad("J4.7", "B"),
        )
    ).model_copy(update={"zones_refilled": False})
    assert (
        checks_for(requirement, evidence)["pcb-return-paths/isolation/signal/isolated"].status
        == "NOT_RUN"
    )


def test_wrong_endpoint_identity_cannot_certify_connectivity() -> None:
    requirement = PcbReturnPathsAnalysis(basis="Synthetic direct return", domains=(domain(),))
    evidence = snapshot(
        (
            pad("J1.7", connected=("J1.7", "J2.7")),
            pad("J2.7", footprint="Synthetic:Wrong", connected=("J1.7", "J2.7")),
        )
    )
    result = checks_for(requirement, evidence)
    assert result["pcb-return-paths/pwm-return/pad/J2.7"].status == "FAIL"
    assert result["pcb-return-paths/pwm-return/connectivity"].status == "FAIL"
