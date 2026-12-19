"""Saved reconciliation findings retain canonical evidence identities."""

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_reconciliation import reconcile_design_lint_reports
from kicad_tooling.hwrepo.design_lint_reconciliation_models import DesignLintReconciliationReport
from tests.design_lint_fixtures import coach, i2c_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("side", ("baseline", "current"))
def test_reconciliation_rejects_altered_retained_fingerprint(side: str) -> None:
    bound = coach(i2c_netlist(pullups=())).model_copy(
        update={
            "project_id": "synthetic",
            "source_hashes": {"board.kicad_sch": "a" * 64},
            "netlist_sha256": "b" * 64,
        }
    )
    source = evaluate("synthetic", bound, DesignLintPolicy())
    report = reconcile_design_lint_reports(source, source)
    assert report.status != "BLOCKED"
    payload = report.model_dump()
    payload[f"{side}_findings"][0]["evidence"]["changed"] = ("synthetic",)
    with pytest.raises(ValueError, match="fingerprint must match"):
        DesignLintReconciliationReport.model_validate(payload)
