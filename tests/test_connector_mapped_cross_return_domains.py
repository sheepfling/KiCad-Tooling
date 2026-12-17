"""Review source-mapped returns across unlike named connector symbols."""

import pytest

from kicad_tooling.hwrepo.connector_mapped_cross_return_domains import (
    mapped_cross_return_domain_candidates,
)
from tests.design_lint_fixtures.mapped_cross_return import (
    cross_return_coverage,
    cross_return_source,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]
RULE_ID = "connector.mapped_cross_return_domain_split"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_cross_named_return_domain_requests_review():
    source = cross_return_source()
    (candidate,) = mapped_cross_return_domain_candidates(source, cross_return_coverage(source))
    assert candidate.evidence["component_pin"] == ("J1.1", "J2.9")
    assert candidate.evidence["assigned_nets"] == ("RETURN_A", "RETURN_B")


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_distinct_domains_scopes_and_common_net_are_quiet():
    source = cross_return_source()
    common = source.model_copy(update={"nets": {"COMMON": ("J1.1", "J2.9")}})
    assert not mapped_cross_return_domain_candidates(
        source, cross_return_coverage(source, separate=True)
    )
    assert not mapped_cross_return_domain_candidates(
        source, cross_return_coverage(source, scopes=True)
    )
    assert not mapped_cross_return_domain_candidates(common, cross_return_coverage(common))


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_stale_and_incomplete_sources_are_quiet():
    source = cross_return_source()
    coverage = cross_return_coverage(source)
    stale = source.model_copy(update={"pin_functions": {"J1.1": "CHANGED", "J2.9": "REFERENCE_B"}})
    assert not mapped_cross_return_domain_candidates(stale, coverage)
    assert not mapped_cross_return_domain_candidates(
        source, coverage.model_copy(update={"status": "INCOMPLETE"})
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_reordered_source_is_stable():
    source = cross_return_source()
    reordered = source.model_copy(update={"nets": dict(reversed(tuple(source.nets.items())))})
    assert mapped_cross_return_domain_candidates(
        source, cross_return_coverage(source)
    ) == mapped_cross_return_domain_candidates(reordered, cross_return_coverage(reordered))


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_cross_return_evidence_rejects_distinct_reviewed_scopes() -> None:
    from kicad_tooling.hwrepo.connector_mapped_role_contacts import source_matched_role_contacts
    from kicad_tooling.hwrepo.design_lint_connector_mapped_cross_return_evidence import (
        MappedCrossReturnEvidence,
    )

    source = cross_return_source()
    scoped = cross_return_coverage(source, scopes=True)
    contacts = source_matched_role_contacts(source, scoped, "return")
    assert len(contacts) == 2
    with pytest.raises(ValueError, match="one reviewed comparison scope"):
        MappedCrossReturnEvidence(source, scoped, contacts)
    unscoped = cross_return_coverage(source)
    assert MappedCrossReturnEvidence(source, unscoped, contacts)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    ("functions", "expected"),
    [
        ({"J1.1": "Pin_1", "J2.9": "GND"}, False),
        ({"J1.1": "Pin_1", "J2.9": "REFERENCE_B"}, True),
        ({"J1.1": "GND", "J2.9": "REFERENCE_B"}, True),
        ({"J1.1": "GND", "J2.9": "GND"}, False),
        ({"J1.1": "GND_VCC", "J2.9": "GND"}, True),
        ({"J1.1": "GND_3V3", "J2.9": "Pin_9"}, True),
        ({"J1.1": "Pin_1", "J2.9": "Pin_9"}, False),
    ],
)
def test_mixed_native_return_metadata_requests_only_uncovered_pairs(functions, expected):
    source = cross_return_source().model_copy(update={"pin_functions": functions})
    candidates = mapped_cross_return_domain_candidates(source, cross_return_coverage(source))
    assert bool(candidates) is expected
