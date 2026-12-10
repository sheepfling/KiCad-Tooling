"""Saved template-adoption status must replay from its retained stage results."""

from __future__ import annotations

from typing import Literal

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.template_models import TemplateAdoptReport

pytestmark = pytest.mark.architecture

_StageStatus = Literal["PASS", "FAIL", "NOT_RUN"]


def _report(
    status: Literal["PASS", "FAIL"],
    preflight: _StageStatus,
    initialization: _StageStatus,
    portable: _StageStatus,
) -> TemplateAdoptReport:
    return TemplateAdoptReport(
        project_id="example-project",
        preflight=preflight,
        initialization=initialization,
        portable=portable,
        status=status,
    )


def test_adoption_pass_requires_every_stage_to_pass() -> None:
    with pytest.raises(ValidationError, match="adoption status must be PASS exactly"):
        _report("PASS", "PASS", "NOT_RUN", "NOT_RUN")


def test_adoption_fail_is_rejected_when_all_stages_pass() -> None:
    with pytest.raises(ValidationError, match="adoption status must be PASS exactly"):
        _report("FAIL", "PASS", "PASS", "PASS")


@pytest.mark.parametrize(
    ("preflight", "initialization", "portable"),
    (
        ("FAIL", "PASS", "PASS"),
        ("PASS", "FAIL", "PASS"),
        ("PASS", "PASS", "NOT_RUN"),
    ),
)
def test_adoption_rejects_stage_outcomes_that_skip_the_lifecycle_order(
    preflight: _StageStatus,
    initialization: _StageStatus,
    portable: _StageStatus,
) -> None:
    with pytest.raises(ValidationError, match="stage outcomes must follow preflight"):
        _report("FAIL", preflight, initialization, portable)


@pytest.mark.parametrize(
    ("preflight", "initialization", "portable"),
    (
        ("FAIL", "NOT_RUN", "NOT_RUN"),
        ("PASS", "NOT_RUN", "NOT_RUN"),
        ("PASS", "FAIL", "NOT_RUN"),
        ("PASS", "PASS", "FAIL"),
    ),
)
def test_adoption_fail_accepts_recorded_failed_or_unrun_stages(
    preflight: _StageStatus,
    initialization: _StageStatus,
    portable: _StageStatus,
) -> None:
    report = _report("FAIL", preflight, initialization, portable)
    restored = TemplateAdoptReport.model_validate_json(report.model_dump_json())

    assert restored == report
    assert restored.build_authorized is False


def test_adoption_pass_round_trips_only_after_all_stages_pass() -> None:
    report = _report("PASS", "PASS", "PASS", "PASS")

    restored = TemplateAdoptReport.model_validate_json(report.model_dump_json())

    assert restored == report
    assert restored.build_authorized is False
