"""Source-bound execution receipts for authored IC decoupling checks."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_ic_decoupling_candidate_evidence import (
    ic_decoupling_map_sha256,
)
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.ic_decoupling import ic_decoupling_map, ic_decoupling_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint, pytest.mark.evidence_lint]
RULE = "power.ic_decoupling_below_project_minimum"


@pytest.mark.design_lint_rule(rule_id=RULE)
@pytest.mark.parametrize("value, count", (("100nF", 0), ("47nF", 1)))
def test_receipt_binds_map_netlist_and_findings(value: str, count: int) -> None:
    mapping = ic_decoupling_map()
    report = evaluate(
        "synthetic-receipt",
        coach(ic_decoupling_netlist((value,))),
        DesignLintPolicy(ic_decoupling_map=mapping),
    )
    run = next(item for item in report.mapped_check_runs if item.rule_id == RULE)
    assert run.status == "EVALUATED"
    assert run.map_sha256 == ic_decoupling_map_sha256(mapping)
    assert run.netlist_sha256 == report.netlist_sha256
    assert run.requirement_count == 1
    assert run.finding_count == count
    payload = report.model_dump(mode="python")
    receipt = next(item for item in payload["mapped_check_runs"] if item["rule_id"] == RULE)
    receipt["finding_count"] = 1 - count
    with pytest.raises(ValidationError, match="finding count"):
        type(report).model_validate(payload)


@pytest.mark.design_lint_rule(rule_id=RULE)
def test_unconfigured_unbound_and_disabled_receipts() -> None:
    observed = ic_decoupling_netlist(("100nF",))
    source = coach(observed)
    unconfigured = evaluate("synthetic", source, DesignLintPolicy())
    run = next(item for item in unconfigured.mapped_check_runs if item.rule_id == RULE)
    assert run.status == "NOT_CONFIGURED"
    mapping = ic_decoupling_map()
    unbound = source.model_copy(update={"netlist_sha256": None})
    blocked = evaluate("synthetic", unbound, DesignLintPolicy(ic_decoupling_map=mapping))
    run = next(item for item in blocked.mapped_check_runs if item.rule_id == RULE)
    assert run.status == "BLOCKED"
    assert blocked.status == "BLOCKED"
    disabled = evaluate(
        "synthetic",
        coach(ic_decoupling_netlist(("47nF",))),
        DesignLintPolicy(
            ic_decoupling_map=mapping,
            rules=(DesignLintRuleOverride(rule_id=RULE, mode="off", reason="Synthetic review"),),
        ),
    )
    run = next(item for item in disabled.mapped_check_runs if item.rule_id == RULE)
    assert run.status == "EVALUATED"
    assert run.mode == "off"
    assert run.finding_count == 1
