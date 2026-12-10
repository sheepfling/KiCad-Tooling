"""Identity validation for opt-in design-lint reconciliation readbacks."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_reconciliation import (
    design_lint_report_sha256,
)
from kicad_tooling.hwrepo.design_lint_reconciliation_readback import (
    build_design_lint_reconciliation_readback,
)
from kicad_tooling.hwrepo.design_lint_reconciliation_readback_models import (
    DesignLintReconciliationReadback,
)
from tests.design_lint_reconciliation_support import reconciliation_report

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


def _readback() -> DesignLintReconciliationReadback:
    baseline = reconciliation_report()
    current = reconciliation_report(next_actions=("Review the source-bound change",))
    return build_design_lint_reconciliation_readback(baseline, current)


def test_readback_binds_exact_current_report_and_evidence_digest() -> None:
    readback = _readback()

    assert readback.reconciliation.current_report_sha256 == design_lint_report_sha256(
        readback.current_report
    )
    assert readback.reconciliation.current_source_hashes == readback.current_report.source_hashes
    assert readback.reconciliation.evidence_changes[0].report_field == "next_actions"


def test_readback_rejects_a_tampered_current_report() -> None:
    payload = _readback().model_dump(mode="json")
    payload["current_report"]["next_actions"] = ["A different report"]

    with pytest.raises(ValidationError, match="Current DesignLintReport does not match"):
        DesignLintReconciliationReadback.model_validate_json(json.dumps(payload))


def test_readback_rejects_tampered_source_identity_and_field_digest() -> None:
    source_payload = _readback().model_dump(mode="json")
    source_payload["reconciliation"]["current_source_hashes"]["schematic.kicad_sch"] = "d" * 64
    with pytest.raises(ValidationError, match="source and policy identities"):
        DesignLintReconciliationReadback.model_validate_json(json.dumps(source_payload))

    digest_payload = _readback().model_dump(mode="json")
    digest_payload["reconciliation"]["evidence_changes"][0]["current_sha256"] = "e" * 64
    with pytest.raises(ValidationError, match="evidence digest does not match"):
        DesignLintReconciliationReadback.model_validate_json(json.dumps(digest_payload))
