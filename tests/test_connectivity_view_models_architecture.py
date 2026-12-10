"""Ownership and serialization contracts for connectivity-view receipt maps."""

from __future__ import annotations

from collections.abc import MutableMapping
from pathlib import Path
from types import MappingProxyType
from typing import cast

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connectivity_view_models import (
    ConnectivityViewReport,
    ConnectivityViewRequest,
)
from kicad_tooling.hwrepo.model_primitives import Digest, RepositoryPath

pytestmark = pytest.mark.architecture


def test_connectivity_view_request_is_frozen_and_rejects_untyped_fields() -> None:
    request = ConnectivityViewRequest(
        root=Path("/repo"),
        receipt=Path("build/electrical/electrical.json"),
        net="PILOT_B",
        output_directory=Path("build/connectivity-view/review"),
    )

    assert request.root == Path("/repo")
    assert request.receipt == Path("build/electrical/electrical.json")
    assert request.net == "PILOT_B"
    assert request.output_directory == Path("build/connectivity-view/review")
    with pytest.raises(ValidationError):
        ConnectivityViewRequest.model_validate(
            {
                "root": Path("/repo"),
                "receipt": Path("build/electrical/electrical.json"),
                "net": "PILOT_B",
                "unexpected": "reject unknown request fields",
            }
        )
    with pytest.raises(ValidationError):
        ConnectivityViewRequest.model_validate(
            {
                "root": "/repo",
                "receipt": "build/electrical/electrical.json",
                "net": "PILOT_B",
            }
        )


def test_connectivity_view_digest_maps_are_frozen_and_keep_json_objects() -> None:
    source_path = RepositoryPath("projects/controller/project.kicad_pro")
    artifact_path = RepositoryPath("index.html")
    source_input = {source_path: Digest("a" * 64)}
    artifact_input = {artifact_path: Digest("b" * 64)}
    report = ConnectivityViewReport(
        project_id="controller",
        net="PILOT_B",
        source_receipt=RepositoryPath("build/electrical/report.json"),
        source_report_sha256=Digest("c" * 64),
        requirements_sha256=Digest("d" * 64),
        source_hashes=source_input,
        source_status="CURRENT",
        observation_status="UNREVIEWED",
        pins=(),
        components=(),
        output_directory="build/connectivity-view/report",
        artifacts_sha256=artifact_input,
    )

    source_input.clear()
    artifact_input.clear()

    assert dict(report.source_hashes) == {source_path: Digest("a" * 64)}
    assert dict(report.artifacts_sha256) == {artifact_path: Digest("b" * 64)}
    assert isinstance(report.source_hashes, MappingProxyType)
    assert isinstance(report.artifacts_sha256, MappingProxyType)
    with pytest.raises(TypeError):
        cast(MutableMapping[RepositoryPath, Digest], report.source_hashes)[source_path] = Digest(
            "e" * 64
        )

    serialized = report.model_dump(mode="json")
    assert serialized["source_hashes"] == {str(source_path): "a" * 64}
    assert serialized["artifacts_sha256"] == {str(artifact_path): "b" * 64}
    assert ConnectivityViewReport.model_validate_json(report.model_dump_json()) == report
