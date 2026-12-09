"""Guard the focused owner and catalog boundary for USB series-path balance."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

RULE_ID = "bus.usb_data_pair_series_path_asymmetry"
OWNER = (
    "kicad_tooling/hwrepo/usb_peer_series_path_balance.py"
    "#usb_data_pair_series_path_asymmetry_candidates"
)

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
]


def test_usb_series_path_rule_has_a_focused_theme_owner() -> None:
    module = HWREPO / "usb_peer_series_path_balance.py"
    dispatcher = HWREPO / "design_lint_usb_peer_group_candidates.py"
    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)

    assert line_count(module) < IMPLEMENTATION_MAX_LINES
    assert line_count(dispatcher) < IMPLEMENTATION_MAX_LINES
    assert rule.theme == "interfaces"
    assert rule.default_mode == "review"
    assert rule.implementation_owner == OWNER
    assert OWNER in rule.implementation_refs
    assert {
        "kicad_tooling/hwrepo/usb_peer_reference_scan.py#scan_usb_peer_reference_reviews",
        "kicad_tooling/hwrepo/usb_peer_map_identity.py#usb_data_interface_matches_endpoint_group",
        "kicad_tooling/hwrepo/resistor_paths.py#resistance_ohms",
    } <= set(rule.implementation_refs)
