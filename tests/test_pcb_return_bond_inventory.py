"""Opt-in inventory of fitted net ties touching reviewed return copper."""

from __future__ import annotations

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


def test_undeclared_fitted_tie_is_detected_without_requiring_a_second_domain() -> None:
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic return contract",
        domains=(domain(endpoints=(endpoint("J1.7", "A"), endpoint("J2.7", "A"))),),
        require_declared_bonds=True,
    )
    group = ("J1.7", "J2.7", "NT1.1")
    tie = PcbNetTieObservation(
        reference="NT1", footprint=NET_TIE, dnp=False, pad_groups=(("NT1.1", "NT1.2"),)
    )
    evidence = snapshot(
        (
            *(
                pad(
                    item,
                    "A",
                    connected=group,
                    footprint=NET_TIE if item.startswith("NT") else "Synthetic:DB9",
                )
                for item in group
            ),
            pad("NT1.2", "B", footprint=NET_TIE),
        ),
        ties=(tie,),
    )
    result = checks_for(requirement, evidence)
    assert result["pcb-return-paths/pwm-return/connectivity"].status == "PASS"
    inventory = result["pcb-return-paths/pwm-return/bond-inventory"]
    assert inventory.status == "FAIL"
    assert "NT1" in inventory.detail

    disabled = requirement.model_copy(update={"require_declared_bonds": False})
    assert "pcb-return-paths/pwm-return/bond-inventory" not in checks_for(disabled, evidence)
    dnp = evidence.model_copy(update={"net_ties": (tie.model_copy(update={"dnp": True}),)})
    assert checks_for(requirement, dnp)[inventory.id].status == "PASS"
    stale = evidence.model_copy(update={"zones_refilled": False})
    assert checks_for(requirement, stale)[inventory.id].status == "NOT_RUN"


def test_declared_bond_is_accepted_and_unrelated_ties_are_ignored() -> None:
    bond = PcbReturnBondRequirement(
        reference="NT1", footprint=NET_TIE, pad_groups=(("NT1.1", "NT1.2"),)
    )
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic reviewed bond",
        domains=(
            domain(
                topology="bonded",
                endpoints=(endpoint("J1.7", "A"), endpoint("J2.7", "B")),
                bonds=(bond,),
            ),
        ),
        require_declared_bonds=True,
    )
    evidence = snapshot(
        (
            pad("J1.7", "A", connected=("J1.7", "NT1.1")),
            pad("NT1.1", "A", footprint=NET_TIE, connected=("J1.7", "NT1.1")),
            pad("J2.7", "B", connected=("J2.7", "NT1.2")),
            pad("NT1.2", "B", footprint=NET_TIE, connected=("J2.7", "NT1.2")),
            pad("NT2.1", "C", footprint=NET_TIE),
            pad("NT2.2", "D", footprint=NET_TIE),
        ),
        ties=(
            PcbNetTieObservation(
                reference="NT1", footprint=NET_TIE, dnp=False, pad_groups=bond.pad_groups
            ),
            PcbNetTieObservation(
                reference="NT2",
                footprint=NET_TIE,
                dnp=False,
                pad_groups=(("NT2.1", "NT2.2"),),
            ),
        ),
    )
    result = checks_for(requirement, evidence)
    assert result["pcb-return-paths/pwm-return/bond-inventory"].status == "PASS"
    assert result["pcb-return-paths/pwm-return/connectivity"].status == "PASS"


def test_declared_tie_detached_from_endpoints_cannot_pass_inventory() -> None:
    bond = PcbReturnBondRequirement(
        reference="NT1", footprint=NET_TIE, pad_groups=(("NT1.1", "NT1.2"),)
    )
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic detached bond",
        domains=(
            domain(
                topology="bonded",
                endpoints=(endpoint("J1.7", "A"), endpoint("J2.7", "B")),
                bonds=(bond,),
            ),
        ),
        require_declared_bonds=True,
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
    )
    result = checks_for(requirement, evidence)
    assert result["pcb-return-paths/pwm-return/bond/NT1"].status == "PASS"
    inventory = result["pcb-return-paths/pwm-return/bond-inventory"]
    assert inventory.status == "FAIL"
    assert "detached" in inventory.detail and "NT1" in inventory.detail
