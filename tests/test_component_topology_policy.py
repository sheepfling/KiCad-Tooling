"""Project decisions for opt-in component topology reviews."""

from typing import Literal

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore, DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_rule_types import DesignLintRuleId
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.design_lint_fixtures import coach
from tests.test_antiparallel_diodes import antiparallel_fixture
from tests.test_fuse_zero_ohm_bypass import bypass_fixture
from tests.test_opposed_polarized_capacitors import opposed_fixture
from tests.test_opposed_series_diodes import series_fixture
from tests.test_parallel_fuses import parallel_fuse_fixture

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint]


@pytest.mark.parametrize(
    "rule,source",
    [
        ("component.fuse_zero_ohm_bypass", bypass_fixture()),
        ("component.fuse_low_resistance_bypass", bypass_fixture(value="1R")),
        ("component.parallel_fuses", parallel_fuse_fixture()),
        ("component.opposed_polarized_capacitors", opposed_fixture()),
        ("component.antiparallel_diodes", antiparallel_fixture()),
        ("component.opposed_series_diodes", series_fixture()),
    ],
)
def test_topology_decisions_are_scoped_to_rule_and_evidence(
    rule: DesignLintRuleId, source: NetlistContract
) -> None:
    observed = coach(source)
    default = evaluate("synthetic-topology", observed, DesignLintPolicy())
    assert not any(f.rule_id == rule for f in default.findings)

    modes: tuple[Literal["review", "block", "off"], ...] = ("review", "block", "off")
    fingerprints: set[str] = set()
    for mode in modes:
        decision = DesignLintRuleOverride(rule_id=rule, mode=mode, reason="Synthetic decision")
        report = evaluate("synthetic-topology", observed, DesignLintPolicy(rules=(decision,)))
        (finding,) = (f for f in report.findings if f.rule_id == rule)
        fingerprints.add(finding.fingerprint)
        assert finding.mode == mode
        assert finding.disposition == ("RULE_OFF" if mode == "off" else "OPEN")
        if mode == "block":
            assert report.status == "FAIL"
            ignore = DesignLintIgnore(
                rule_id=rule, fingerprint=finding.fingerprint, reason="Reviewed"
            )
            ignored = evaluate(
                "synthetic-topology",
                observed,
                DesignLintPolicy(rules=(decision,), ignores=(ignore,)),
            )
            (resolved,) = (f for f in ignored.findings if f.rule_id == rule)
            assert resolved.disposition == "IGNORED"
            assert resolved.reason == "Reviewed"
            assert not ignored.stale_ignores
    assert len(fingerprints) == 1


def test_changed_evidence_does_not_reuse_a_topology_ignore() -> None:
    source = antiparallel_fixture()
    rule: DesignLintRuleId = "component.antiparallel_diodes"
    decision = DesignLintRuleOverride(rule_id=rule, mode="block", reason="Synthetic decision")
    policy = DesignLintPolicy(rules=(decision,))
    original = evaluate("synthetic-topology", coach(source), policy)
    (finding,) = (f for f in original.findings if f.rule_id == rule)
    ignore = DesignLintIgnore(rule_id=rule, fingerprint=finding.fingerprint, reason="Reviewed")
    renamed = source.model_copy(update={"nets": {"C": source.nets["A"], "D": source.nets["B"]}})
    report = evaluate(
        "synthetic-topology", coach(renamed), DesignLintPolicy(rules=(decision,), ignores=(ignore,))
    )
    (changed,) = (f for f in report.findings if f.rule_id == rule)
    assert changed.fingerprint != finding.fingerprint
    assert changed.disposition == "OPEN"
    assert report.stale_ignores == (ignore,)
    assert report.status == "FAIL"
