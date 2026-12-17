"""Review source-mapped supplies across unlike named connector symbols."""

import pytest

from kicad_tooling.hwrepo.connector_mapped_cross_supply_domains import (
    mapped_cross_supply_domain_candidates,
)
from tests.design_lint_fixtures.mapped_cross_supply import (
    cross_supply_coverage,
    cross_supply_source,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]
RULE_ID = "connector.mapped_cross_supply_domain_split"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_cross_supply_evidence_rejects_distinct_reviewed_scopes() -> None:
    from kicad_tooling.hwrepo.connector_mapped_role_contacts import source_matched_role_contacts
    from kicad_tooling.hwrepo.design_lint_connector_mapped_cross_supply_evidence import (
        MappedCrossSupplyEvidence,
    )

    source = cross_supply_source()
    scoped = cross_supply_coverage(source, scopes=True)
    contacts = source_matched_role_contacts(source, scoped, "supply")
    assert len(contacts) == 2
    with pytest.raises(ValueError, match="one reviewed comparison scope"):
        MappedCrossSupplyEvidence(source, scoped, contacts)
    assert MappedCrossSupplyEvidence(source, cross_supply_coverage(source), contacts)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_cross_named_supply_domain_requests_review():
    source = cross_supply_source()
    (candidate,) = mapped_cross_supply_domain_candidates(source, cross_supply_coverage(source))
    assert candidate.evidence["component_pin"] == ("J1.1", "J2.9")
    assert candidate.evidence["assigned_nets"] == ("SUPPLY_A", "SUPPLY_B")


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_distinct_domains_scopes_and_common_net_are_quiet():
    source = cross_supply_source()
    common = source.model_copy(update={"nets": {"COMMON": ("J1.1", "J2.9")}})
    assert not mapped_cross_supply_domain_candidates(
        source, cross_supply_coverage(source, separate=True)
    )
    assert not mapped_cross_supply_domain_candidates(
        source, cross_supply_coverage(source, scopes=True)
    )
    assert not mapped_cross_supply_domain_candidates(common, cross_supply_coverage(common))


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_stale_and_incomplete_sources_are_quiet():
    source = cross_supply_source()
    coverage = cross_supply_coverage(source)
    stale = source.model_copy(update={"pin_functions": {"J1.1": "CHANGED", "J2.9": "REFERENCE_B"}})
    assert not mapped_cross_supply_domain_candidates(stale, coverage)
    assert not mapped_cross_supply_domain_candidates(
        source, coverage.model_copy(update={"status": "INCOMPLETE"})
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_reordered_source_is_stable():
    source = cross_supply_source()
    reordered = source.model_copy(update={"nets": dict(reversed(tuple(source.nets.items())))})
    assert mapped_cross_supply_domain_candidates(
        source, cross_supply_coverage(source)
    ) == mapped_cross_supply_domain_candidates(reordered, cross_supply_coverage(reordered))


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_distinct_native_supply_categories_share_reviewed_domain():
    source = cross_supply_source().model_copy(
        update={
            "pin_functions": {"J1.1": "VIN", "J2.9": "VCC"},
        }
    )
    assert len(mapped_cross_supply_domain_candidates(source, cross_supply_coverage(source))) == 1
    same_category = source.model_copy(update={"pin_functions": {"J1.1": "VCC", "J2.9": "VCC"}})
    assert not mapped_cross_supply_domain_candidates(
        same_category, cross_supply_coverage(same_category)
    )
