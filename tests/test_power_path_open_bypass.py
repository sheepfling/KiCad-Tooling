"""An explicitly open forbidden bridge cannot establish a complete bypass."""

import pytest

from kicad_tooling.hwrepo.power_paths import power_path_mismatches
from tests.test_power_path_forbidden_bypass import bypass_map, bypass_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("pin", ("R9.1", "R9.2"))
def test_open_forbidden_bridge_requires_review_of_incomplete_evidence(pin):
    source = bypass_netlist()
    assert any(
        "bridges VIN and VLOAD" in issue
        for m in power_path_mismatches(bypass_map(), source)
        for issue in m.issues
    )
    opened = source.model_copy(update={"unconnected_nets": {"open": (pin,)}})
    issues = [issue for m in power_path_mismatches(bypass_map(), opened) for issue in m.issues]
    assert any("bypass pin assignments are incomplete" in issue for issue in issues)
    assert not any("bridges VIN and VLOAD" in issue for issue in issues)
