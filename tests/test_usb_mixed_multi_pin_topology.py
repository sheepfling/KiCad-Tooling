"""Review USB protection arrays attached to a mixed direct and split topology."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.models import DesignLintRuleOverride
from tests.usb_data_path_support import (
    lint_report,
    usb_inline_component_map,
    usb_inline_component_netlist,
)
from tests.usb_peer_reference_support import usb_peer_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint]

RULE_ID = "bus.usb_unmapped_multi_pin_topology"


def _mixed_usb_topology(*, shared_line: str = "D+"):
    observed = usb_inline_component_netlist()
    nets = dict(observed.nets)
    shared_net = f"USB_{shared_line}_SHARED"
    if shared_line == "D+":
        nets[shared_net] = (*nets.pop("USB_DP_PORT"), *nets.pop("USB_DP_PHY"))
    else:
        nets[shared_net] = (*nets.pop("USB_DM_PORT"), *nets.pop("USB_DM_PHY"))
    return observed.model_copy(update={"nets": nets})


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("shared_line", ("D+", "D-"), ids=("positive-direct", "negative-direct"))
def test_unmapped_mixed_direct_and_split_multi_pin_topology_requests_review(
    shared_line: str,
) -> None:
    report = lint_report(_mixed_usb_topology(shared_line=shared_line), path_map=None)

    finding = next(item for item in report.findings if item.rule_id == RULE_ID)
    assert finding.mode == "review"
    assert finding.evidence["USB_topology_kind"] == ("mixed_endpoint_nets",)
    assert "three distinct USB 2.0 endpoint nets" in finding.message
    if shared_line == "D+":
        assert "USB_D-_shared_net" not in finding.evidence
        assert finding.evidence["USB_D+_shared_net"] == ("USB_D+_SHARED: U2.1, U2.2",)
        assert finding.evidence["USB_D-_connector_side"] == ("USB_DM_PORT: U2.3",)
        assert finding.evidence["USB_D-_PHY_side"] == ("USB_DM_PHY: U2.4",)
    else:
        assert "USB_D+_shared_net" not in finding.evidence
        assert finding.evidence["USB_D-_shared_net"] == ("USB_D-_SHARED: U2.3, U2.4",)
        assert finding.evidence["USB_D+_connector_side"] == ("USB_DP_PORT: U2.1",)
        assert finding.evidence["USB_D+_PHY_side"] == ("USB_DP_PHY: U2.2",)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_direct_usb_pair_without_a_multi_pin_attachment_is_a_valid_control() -> None:
    report = lint_report(usb_peer_netlist(), path_map=None)

    assert not any(item.rule_id == RULE_ID for item in report.findings)
    assert report.usb_peer_reference_coverage is not None
    assert report.usb_peer_reference_coverage.unsupported_multi_pin_paths == ()


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_exact_map_or_rule_override_resolves_mixed_topology_prompt() -> None:
    observed = _mixed_usb_topology()
    mapped = lint_report(observed, usb_inline_component_map())
    prompt = next(item for item in lint_report(observed, None).findings if item.rule_id == RULE_ID)
    blocked = lint_report(
        observed,
        None,
        override=DesignLintRuleOverride(
            rule_id=RULE_ID,
            mode="block",
            reason="Synthetic project requires USB protection topology coverage",
        ),
    )

    assert not any(item.rule_id == RULE_ID for item in mapped.findings)
    assert any(item.rule_id == "bus.usb_data_path_mismatch" for item in mapped.findings)
    blocked_finding = next(item for item in blocked.findings if item.rule_id == RULE_ID)
    assert blocked_finding.mode == "block"
    assert blocked_finding.fingerprint == prompt.fingerprint


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_single_line_attachment_remains_outside_the_mixed_pair_candidate() -> None:
    observed = _mixed_usb_topology()
    nets = dict(observed.nets)
    nets["USB_D-_PHY"] = ("U1.2",)
    nets["GND"] = (*nets["GND"], "U2.4")
    report = lint_report(observed.model_copy(update={"nets": nets}), path_map=None)

    assert not any(item.rule_id == RULE_ID for item in report.findings)
    assert report.usb_peer_reference_coverage is not None
    assert report.usb_peer_reference_coverage.unsupported_multi_pin_paths == ()


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_mixed_topology_fingerprint_is_stable_under_netlist_mapping_order() -> None:
    observed = _mixed_usb_topology()
    reordered = observed.model_copy(
        update={
            "components": dict(reversed(tuple(observed.components.items()))),
            "nets": dict(reversed(tuple(observed.nets.items()))),
            "component_symbols": dict(reversed(tuple(observed.component_symbols.items()))),
            "component_pin_numbers": dict(reversed(tuple(observed.component_pin_numbers.items()))),
        }
    )
    first = next(item for item in lint_report(observed, None).findings if item.rule_id == RULE_ID)
    second = next(item for item in lint_report(reordered, None).findings if item.rule_id == RULE_ID)

    assert (second.fingerprint, second.evidence) == (first.fingerprint, first.evidence)
