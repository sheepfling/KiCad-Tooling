"""Check source identity and projection for USB-C SBU candidate records."""

from __future__ import annotations

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.design_lint_usb_c_sbu_candidate_evidence import (
    UsbCSbuSameNetCandidate,
    UsbCSbuUnconnectedPinCandidate,
)
from kicad_tooling.hwrepo.usb_c_sbu_same_net import usb_c_sbu_same_net_candidates
from kicad_tooling.hwrepo.usb_c_sbu_unconnected_pin import usb_c_sbu_unconnected_pin_candidates
from tests.design_lint_fixtures.usb_c_sbu_named_rail import usb_c_sbu_named_rail_netlist
from tests.design_lint_fixtures.usb_c_sbu_same_net import usb_c_sbu_same_net_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.evidence_lint]


@pytest.mark.design_lint_rule(rule_id="bus.usb_c_sbu_unconnected_pin")
def test_open_pin_candidate_retains_and_checks_its_netlist_source() -> None:
    observed = usb_c_sbu_named_rail_netlist(sbu1_net=None, sbu2_net="SBU2_BUS")
    candidate = usb_c_sbu_unconnected_pin_candidates(observed)[0]

    assert isinstance(candidate, UsbCSbuUnconnectedPinCandidate)
    assert candidate.source_evidence.observed is observed
    assert candidate.evidence == {
        "U1.1": (),
        "function": ("SBU1",),
        "usb_c_sbu_role": ("SBU1",),
        "paired_pin": ("U1.2",),
        "paired_function": ("SBU2",),
        "paired_net": ("SBU2_BUS",),
    }

    stale_finding = replace(candidate.source_evidence.finding, paired_net="STALE_NET")
    with pytest.raises(ValueError, match="paired net"):
        replace(candidate.source_evidence, finding=stale_finding)

    stale_inventory = observed.model_copy(
        update={"pin_functions": {**observed.pin_functions, "U1.3": "SBU2"}}
    )
    with pytest.raises(ValueError, match="outside the native pin inventory"):
        usb_c_sbu_unconnected_pin_candidates(stale_inventory)


@pytest.mark.design_lint_rule(rule_id="bus.usb_c_sbu_same_net")
def test_shared_net_candidate_retains_and_checks_its_netlist_source() -> None:
    observed = usb_c_sbu_same_net_netlist()
    candidate = usb_c_sbu_same_net_candidates(observed)[0]

    assert isinstance(candidate, UsbCSbuSameNetCandidate)
    assert candidate.source_evidence.observed is observed
    assert candidate.evidence == {
        "component": ("U1",),
        "SBU1_pin": ("U1.1",),
        "SBU1_function": ("SBU1",),
        "SBU2_pin": ("U1.2",),
        "SBU2_function": ("SBU2",),
        "net": ("SBU_SHARED",),
    }

    with pytest.raises(ValueError, match="both current assignments"):
        replace(candidate.source_evidence, net="STALE_NET")


@pytest.mark.design_lint_rule(rule_id="bus.usb_c_sbu_same_net")
@pytest.mark.parametrize("pin", ("U1.1", "U1.2"))
def test_open_sbu_role_cannot_establish_shared_net(pin: str) -> None:
    observed = usb_c_sbu_same_net_netlist()
    source = usb_c_sbu_same_net_candidates(observed)[0].source_evidence
    contradictory = observed.model_copy(update={"unconnected_nets": {"open": (pin,)}})
    assert not usb_c_sbu_same_net_candidates(contradictory)
    with pytest.raises(ValueError, match="explicitly unconnected"):
        replace(source, observed=contradictory)
