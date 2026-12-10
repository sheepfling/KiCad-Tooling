"""Guard typed outcome flow between overview and verification history."""

from __future__ import annotations

import ast
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.review_overview_models import OverviewItem, OverviewOutcomeText
from kicad_tooling.hwrepo.review_overview_result import receipt_result
from kicad_tooling.hwrepo.verification_history_models import HistoryEvidence
from tests.lint_architecture_support import REPO_ROOT

pytestmark = pytest.mark.architecture


def test_outcome_fields_share_a_named_nonempty_contract() -> None:
    overview_fields = get_type_hints(OverviewItem, include_extras=True)
    history_fields = get_type_hints(HistoryEvidence, include_extras=True)
    result_fields = get_type_hints(receipt_result, include_extras=True)

    assert overview_fields["status"] == OverviewOutcomeText
    assert history_fields["status"] == OverviewOutcomeText
    assert result_fields["status"] == OverviewOutcomeText
    assert history_fields["captured_freshness"] is not history_fields["status"]
    assert history_fields["integrity"] is not history_fields["status"]


def test_history_capture_preserves_outcome_and_records_integrity_independently() -> None:
    path = REPO_ROOT / "kicad_tooling/hwrepo/verification_history_evidence.py"
    tree = ast.parse(path.read_text(), filename=str(path))
    calls = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "HistoryEvidence"
    ]
    route = next(
        call
        for call in calls
        if {keyword.arg for keyword in call.keywords}
        >= {"status", "captured_freshness", "integrity"}
    )
    routed = {
        keyword.arg: ast.unparse(keyword.value)
        for keyword in route.keywords
        if keyword.arg in {"status", "captured_freshness", "integrity"}
    }

    assert routed["status"] == "item.status"
    assert routed["captured_freshness"] == "item.freshness"
    assert routed["integrity"] == "state"
