"""Guard the grounding-view report's serialized digest-map contract."""

from __future__ import annotations

import json
from collections.abc import Mapping
from types import MappingProxyType
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.grounding_view_models import GroundingViewReport
from kicad_tooling.hwrepo.source_state_models import SerializedPathDigestInventory

pytestmark = pytest.mark.architecture


def _report(artifacts: Mapping[str, str]) -> GroundingViewReport:
    return GroundingViewReport(
        project_id="controller",
        net="GND",
        basis="Project-authored ground domain",
        source_receipt="build/electrical/run/electrical.json",
        source_report_sha256="a" * 64,
        requirements_sha256="b" * 64,
        observation_status="UNREVIEWED",
        source_status="UNKNOWN",
        pins=(),
        output_directory="build/grounding-view/controller",
        artifacts_sha256=artifacts,
    )


def test_artifact_digest_inventory_is_typed_frozen_and_json_stable() -> None:
    assert (
        get_type_hints(GroundingViewReport, include_extras=True)["artifacts_sha256"]
        is SerializedPathDigestInventory
    )

    supplied = {"index.html": "c" * 64}
    report = _report(supplied)
    supplied["index.html"] = "d" * 64
    supplied["extra.json"] = "e" * 64

    assert isinstance(report.artifacts_sha256, MappingProxyType)
    assert dict(report.artifacts_sha256) == {"index.html": "c" * 64}
    with pytest.raises(TypeError):
        report.artifacts_sha256["index.html"] = "f" * 64  # type: ignore[index]

    serialized = json.loads(report.model_dump_json())
    assert serialized["artifacts_sha256"] == {"index.html": "c" * 64}
    restored = GroundingViewReport.model_validate_json(report.model_dump_json())
    assert restored == report
    assert isinstance(restored.artifacts_sha256, MappingProxyType)
