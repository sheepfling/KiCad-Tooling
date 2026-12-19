"""Saved finding identities must match their retained evidence."""

import json

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from tests.design_lint_fixtures import coach, i2c_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("mutation", ("fingerprint", "subject", "evidence", "duplicate"))
def test_saved_finding_identity_rejects_tampering(mutation: str) -> None:
    report = evaluate("synthetic-fingerprint", coach(i2c_netlist(pullups=())), DesignLintPolicy())
    payload = report.model_dump(mode="json")
    assert payload["findings"]
    finding = payload["findings"][0]
    if mutation == "fingerprint":
        finding["fingerprint"] = "a" * 64
    elif mutation == "subject":
        finding["subject"] += " changed"
    elif mutation == "evidence":
        finding["evidence"]["changed"] = ["synthetic"]
    else:
        payload["findings"].append(finding.copy())
    with pytest.raises(ValidationError, match="fingerprint"):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_saved_finding_identity_allows_evidence_order_changes() -> None:
    report = evaluate("synthetic-fingerprint", coach(i2c_netlist(pullups=())), DesignLintPolicy())
    payload = report.model_dump(mode="json")
    for finding in payload["findings"]:
        for values in finding["evidence"].values():
            values.reverse()
    assert DesignLintReport.model_validate_json(json.dumps(payload)).findings
