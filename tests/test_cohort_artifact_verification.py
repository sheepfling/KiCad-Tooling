"""Local cohort verification checks complete artifact identities without exposing paths."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.cohort_artifact_verification import verify_cohort_artifacts
from kicad_tooling.hwrepo.cohort_measurement_identity import (
    CohortArtifactIdentity,
    CohortNativeIdentity,
    CohortRunIdentity,
)
from kicad_tooling.hwrepo.cohort_measurement_models import CohortMeasurement
from kicad_tooling.hwrepo.evidence import digest

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


def _identity(source: Path, export: Path, report: Path) -> CohortRunIdentity:
    return CohortRunIdentity(
        baseline_commit="a" * 40,
        candidate_commit="b" * 40,
        sources=(CohortArtifactIdentity(id="source", sha256=digest(source)),),
        native=CohortNativeIdentity(
            kicad_version="10.0.5",
            image="kicad:10.0.5@sha256:" + "c" * 64,
            exports=(CohortArtifactIdentity(id="netlist", sha256=digest(export)),),
            report_sha256=digest(report),
        ),
    )


def test_local_artifacts_require_exact_sets_and_hashes(tmp_path: Path) -> None:
    source, export, report = (tmp_path / name for name in ("source", "export", "report"))
    for path in (source, export, report):
        path.write_text(path.name)
    identity = _identity(source, export, report)
    assert verify_cohort_artifacts(identity, {"source": source}, {"netlist": export}, report) == {
        "sources": 1,
        "exports": 1,
        "native_reports": 1,
    }
    with pytest.raises(ValueError, match="source IDs"):
        verify_cohort_artifacts(identity, {}, {"netlist": export}, report)
    with pytest.raises(ValueError, match="export IDs"):
        verify_cohort_artifacts(identity, {"source": source}, {}, report)
    with pytest.raises(ValueError, match="native report"):
        verify_cohort_artifacts(identity, {"source": source}, {"netlist": export}, None)
    export.write_text("changed")
    with pytest.raises(ValueError, match="export hash mismatch"):
        verify_cohort_artifacts(identity, {"source": source}, {"netlist": export}, report)


def test_cli_verifies_relative_manifest_without_printing_paths(tmp_path: Path) -> None:
    source, export, report = (tmp_path / name for name in ("source", "export", "report"))
    for path in (source, export, report):
        path.write_text(path.name)
    identity = _identity(source, export, report)
    evidence = tmp_path / "evidence"
    evidence.write_text("review")
    record = tmp_path / "record"
    record.write_text(
        CohortMeasurement(
            measurement_id="synthetic",
            baseline_revision=identity.baseline_commit,
            candidate_revision=identity.candidate_commit,
            permission_basis="Synthetic",
            evidence_sha256=digest(evidence),
            run_identity=identity,
        ).model_dump_json()
    )
    manifest = tmp_path / "manifest"
    manifest.write_text(
        json.dumps(
            {
                "sources": {"source": "source"},
                "exports": {"netlist": "export"},
                "native_report": "report",
            }
        )
    )
    command = [
        sys.executable,
        "-I",
        "-m",
        "kicad_tooling.hwrepo.cohort_measurement",
        str(record),
        "--evidence",
        str(evidence),
        "--artifacts",
        str(manifest),
    ]
    result = subprocess.run(command, capture_output=True, text=True, check=True)
    assert json.loads(result.stdout)["local_artifacts_verified"]["exports"] == 1
    assert str(tmp_path) not in result.stdout
    source.write_text("changed")
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    assert result.returncode != 0 and "source hash mismatch" in result.stderr
