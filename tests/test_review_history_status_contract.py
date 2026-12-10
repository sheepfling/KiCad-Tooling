"""Keep report outcome text separate from evidence freshness and integrity."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.review_overview_models import OverviewItem
from kicad_tooling.hwrepo.verification_history_models import HistoryEvidence


def test_overview_keeps_outcome_text_distinct_from_freshness() -> None:
    outcome = "Native PASS; lint REVIEW"

    item = OverviewItem(
        kind="findings",
        status=outcome,
        freshness="STALE",
    )

    assert item.status == outcome
    assert item.freshness == "STALE"


def test_history_preserves_outcome_text_and_current_integrity_separately() -> None:
    outcome = "Native PASS; lint REVIEW"
    record = HistoryEvidence(
        kind="findings",
        status=outcome,
        captured_freshness="CURRENT",
        integrity="STALE",
    )

    restored = HistoryEvidence.model_validate_json(record.model_dump_json())

    assert restored.status == outcome
    assert restored.captured_freshness == "CURRENT"
    assert restored.integrity == "STALE"


@pytest.mark.parametrize("status", ["", "  "])
def test_outcome_text_must_not_be_empty(status: str) -> None:
    with pytest.raises(ValidationError):
        OverviewItem(kind="native", status=status)
