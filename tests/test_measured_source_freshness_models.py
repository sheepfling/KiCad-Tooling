"""Typed freshness state contracts shared by retained measurement reviews."""

from __future__ import annotations

from typing import get_args

import pytest

from kicad_tooling.hwrepo.measured_comparison_models import (
    MeasuredRunIdentity,
    MeasuredVoltageRunReview,
)
from kicad_tooling.hwrepo.measured_source_freshness_models import (
    MeasuredSourceFreshnessReason,
    MeasuredSourceFreshnessRecord,
    MeasuredSourceFreshnessStatus,
    validate_source_freshness_projection,
)
from kicad_tooling.hwrepo.physical_voltage_models import PhysicalVoltageReviewReport
from kicad_tooling.hwrepo.thermal_review_models import ThermalReviewReport

EXPECTED_DIGEST = "a" * 64
OBSERVED_DIGEST = "b" * 64
SOURCE_PATH = "projects/controller/docs/measurement.csv"


@pytest.mark.parametrize(
    ("status", "reason", "observed_sha256", "is_current"),
    [
        (MeasuredSourceFreshnessStatus.CURRENT, None, EXPECTED_DIGEST, True),
        (
            MeasuredSourceFreshnessStatus.CHANGED,
            MeasuredSourceFreshnessReason.SOURCE_BYTES_CHANGED,
            OBSERVED_DIGEST,
            False,
        ),
        (
            MeasuredSourceFreshnessStatus.MISSING,
            MeasuredSourceFreshnessReason.SOURCE_FILE_MISSING,
            None,
            False,
        ),
        (
            MeasuredSourceFreshnessStatus.UNAVAILABLE,
            MeasuredSourceFreshnessReason.SOURCE_UNAVAILABLE,
            None,
            False,
        ),
    ],
)
def test_source_freshness_record_keeps_each_observation_state(
    status: MeasuredSourceFreshnessStatus,
    reason: MeasuredSourceFreshnessReason | None,
    observed_sha256: str | None,
    is_current: bool,
) -> None:
    record = MeasuredSourceFreshnessRecord(
        status=status,
        reason=reason,
        path=SOURCE_PATH,
        expected_sha256=EXPECTED_DIGEST,
        observed_sha256=observed_sha256,
    )

    assert record.is_current is is_current
    assert record.path == SOURCE_PATH
    assert record.expected_sha256 == EXPECTED_DIGEST
    assert record.observed_sha256 == observed_sha256


@pytest.mark.parametrize(
    ("status", "reason", "observed_sha256"),
    [
        (MeasuredSourceFreshnessStatus.CURRENT, None, OBSERVED_DIGEST),
        (
            MeasuredSourceFreshnessStatus.CHANGED,
            MeasuredSourceFreshnessReason.SOURCE_BYTES_CHANGED,
            EXPECTED_DIGEST,
        ),
        (
            MeasuredSourceFreshnessStatus.MISSING,
            MeasuredSourceFreshnessReason.SOURCE_FILE_MISSING,
            OBSERVED_DIGEST,
        ),
        (
            MeasuredSourceFreshnessStatus.UNAVAILABLE,
            MeasuredSourceFreshnessReason.SOURCE_FILE_MISSING,
            None,
        ),
    ],
)
def test_source_freshness_record_rejects_inconsistent_observation(
    status: MeasuredSourceFreshnessStatus,
    reason: MeasuredSourceFreshnessReason | None,
    observed_sha256: str | None,
) -> None:
    with pytest.raises(ValueError):
        MeasuredSourceFreshnessRecord(
            status=status,
            reason=reason,
            path=SOURCE_PATH,
            expected_sha256=EXPECTED_DIGEST,
            observed_sha256=observed_sha256,
        )


def test_legacy_projection_is_optional_but_schema_v2_requires_typed_state() -> None:
    validate_source_freshness_projection(False, EXPECTED_DIGEST, SOURCE_PATH, None, required=False)
    with pytest.raises(ValueError, match="Schema version 2"):
        validate_source_freshness_projection(
            False, EXPECTED_DIGEST, SOURCE_PATH, None, required=True
        )


def test_all_measured_review_models_use_the_shared_freshness_owner() -> None:
    consumers = (
        PhysicalVoltageReviewReport,
        ThermalReviewReport,
        MeasuredVoltageRunReview,
        MeasuredRunIdentity,
    )
    for consumer in consumers:
        annotation = consumer.model_fields["source_freshness"].annotation
        assert MeasuredSourceFreshnessRecord in get_args(annotation)
    assert MeasuredSourceFreshnessRecord.__module__ == (
        "kicad_tooling.hwrepo.measured_source_freshness_models"
    )
