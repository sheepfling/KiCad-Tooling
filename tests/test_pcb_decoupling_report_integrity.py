"""Reject contradictory retained PCB decoupling coverage records."""

import pytest
from pydantic import ValidationError

from tests.pcb_decoupling_support import coverage_report, mapping, requirement, snapshot

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.decoupling_proximity"),
]


def test_selected_capacitors_must_agree_with_retained_evidence() -> None:
    report = coverage_report(mapping(requirement()), snapshot(), netlist_sha256="f" * 64)
    entry = report.entries[0]
    data = entry.model_dump()
    assert type(entry).model_validate(data) == entry
    for changes in (
        {"selected_capacitors": ("C2",)},
        {"selected_capacitors": ("C1", "c1")},
        {"status": "INCOMPLETE"},
        {"candidates": ({**data["candidates"][0], "eligible": False},)},
    ):
        with pytest.raises(ValidationError):
            type(entry).model_validate({**data, **changes})


def test_report_status_and_inventory_must_agree() -> None:
    report = coverage_report(mapping(requirement()), snapshot(), netlist_sha256="f" * 64)
    data = report.model_dump()
    for changes in (
        {"status": "INCOMPLETE"},
        {"entries": ()},
        {"entries": (*data["entries"], *data["entries"])},
        {"status": "DISABLED"},
    ):
        with pytest.raises(ValidationError):
            type(report).model_validate({**data, **changes})
