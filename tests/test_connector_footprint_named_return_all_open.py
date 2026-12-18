"""Review named passive returns open across all matching connector aliases."""

from functools import partial

import pytest

from tests.connector_footprint_peer_support import lint_report, named_passive_contact_open_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.return_path_lint]
RULE_ID = "connector.footprint_named_return_all_open"
source = partial(
    named_passive_contact_open_netlist,
    function="SIGNAL_GND",
    target_assignments=(None, None),
)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_named_return_all_open_is_reviewed() -> None:
    report = lint_report(source())
    finding = next(item for item in report.findings if item.rule_id == RULE_ID)
    assert finding.evidence["open_pins"] == ("J1.2", "J2.2")
    assert finding.evidence["common_anchor_pin_numbers"] == ("1",)
    assert report.connector_peer_pin_coverage is not None
    assert (
        report.connector_peer_pin_coverage.footprint_alias_coverage.named_return_all_open_finding_count
        == 1
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_named_return_all_open_controls() -> None:
    for observed in (
        source(target_assignments=("GND", "GND")),
        source(anchor_assignments=("A", "B")),
        source(function="SHIELD"),
        source(function="VDD"),
        source(function="Pin_2"),
        source(dnp=("J2",)),
        source(part_id="SYNTHETIC-001"),
        source(missing_metadata_pin="J2.2"),
    ):
        assert RULE_ID not in {item.rule_id for item in lint_report(observed).findings}


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_named_return_all_open_is_stable_under_reordering() -> None:
    observed = source()
    reordered = observed.model_copy(update={"nets": dict(reversed(tuple(observed.nets.items())))})
    first = next(item for item in lint_report(observed).findings if item.rule_id == RULE_ID)
    second = next(item for item in lint_report(reordered).findings if item.rule_id == RULE_ID)
    assert first.fingerprint == second.fingerprint
