"""Retained mapped role-sharing findings must agree with their sources."""

import pytest

from kicad_tooling.hwrepo.design_lint_connectivity_snapshot import capture_connectivity_snapshot
from kicad_tooling.hwrepo.design_lint_report_mapped_contact_sharing import (
    validate_mapped_contact_sharing_findings,
)
from tests.design_lint_fixtures.connector_mapped_signal_sharing import (
    signal_sharing_coverage,
    signal_sharing_netlist,
    signal_sharing_report,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
]

_CASES = (
    ("connector.mapped_shield_signal_share_net", ("shield", "signal")),
    ("connector.mapped_signal_return_share_net", ("return", "signal")),
    ("connector.mapped_signal_supply_share_net", ("supply", "signal")),
    ("connector.mapped_supply_return_share_net", ("supply", "return")),
    ("connector.mapped_shield_supply_share_net", ("supply", "shield")),
    ("connector.mapped_shield_return_share_net", ("shield", "return")),
)


@pytest.mark.parametrize(("rule", "roles"), _CASES)
def test_saved_role_sharing_rejects_tampering(rule, roles):
    observed = signal_sharing_netlist()
    coverage = signal_sharing_coverage(observed, roles=roles)
    report, _ = signal_sharing_report(observed, coverage=coverage)
    finding = next(item for item in report.findings if item.rule_id == rule)
    snapshot = capture_connectivity_snapshot(
        "synthetic", observed, {"synthetic.kicad_sch": "b" * 64}, "a" * 64, "10.0.5", "synthetic"
    )
    validate_mapped_contact_sharing_findings(coverage, snapshot, (finding,))
    for key, value in (
        ("assigned_net", ("OTHER",)),
        ("interface_catalog_sha256", ("a" * 64,)),
        (f"{roles[0]}_component_pin", ("J9.1",)),
        (f"{roles[1]}_interface_signal", ("FORGED",)),
    ):
        forged = finding.model_copy(update={"evidence": {**finding.evidence, key: value}})
        with pytest.raises(ValueError, match="Mapped contact sharing"):
            validate_mapped_contact_sharing_findings(coverage, snapshot, (forged,))
    with pytest.raises(ValueError, match="unique rule and net"):
        validate_mapped_contact_sharing_findings(coverage, snapshot, (finding, finding))
    with pytest.raises(ValueError, match="complete catalog"):
        validate_mapped_contact_sharing_findings(None, snapshot, (finding,))

    pin = "J1.1"
    state = snapshot.pin_states[pin].model_copy(update={"net": "OTHER", "peers": ()})
    changed = snapshot.model_copy(update={"pin_states": {**snapshot.pin_states, pin: state}})
    with pytest.raises(ValueError, match="native connectivity"):
        validate_mapped_contact_sharing_findings(coverage, changed, (finding,))
