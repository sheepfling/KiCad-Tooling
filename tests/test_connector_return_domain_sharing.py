"""Review distinct mapped return domains on a shared native net."""

import pytest

from kicad_tooling.hwrepo.connector_mapped_return_domains_shared import (
    shared_return_domain_candidates,
)
from tests.design_lint_fixtures.connector_return_domain_sharing import return_domain_fixture

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]
RULE_ID = "connector.mapped_return_domains_share_net"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_distinct_return_domains_share_net():
    observed, coverage = return_domain_fixture()
    findings = shared_return_domain_candidates(observed, coverage)
    assert len(findings) == 1
    assert findings[0].evidence["component_pin"] == ("J1.2", "J2.5")
    assert findings[0].evidence["reviewed_voltage_domains"] == ("chassis-return", "signal-return")


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_return_domain_controls():
    observed, coverage = return_domain_fixture(common=False)
    assert not shared_return_domain_candidates(observed, coverage)
    observed, coverage = return_domain_fixture(same_domain=True)
    assert not shared_return_domain_candidates(observed, coverage)
    observed, coverage = return_domain_fixture()
    assert not shared_return_domain_candidates(
        observed, coverage.model_copy(update={"status": "INCOMPLETE"})
    )
    assert not shared_return_domain_candidates(
        observed.model_copy(update={"dnp_components": ("J2",)}), coverage
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_return_domain_order_is_stable():
    observed, coverage = return_domain_fixture()
    reordered = observed.model_copy(update={"nets": dict(reversed(tuple(observed.nets.items())))})
    first = shared_return_domain_candidates(observed, coverage)
    second = shared_return_domain_candidates(reordered, coverage)
    assert [(c.rule_id, c.evidence) for c in first] == [(c.rule_id, c.evidence) for c in second]
