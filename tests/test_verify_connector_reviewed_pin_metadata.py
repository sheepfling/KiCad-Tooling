"""Reviewed connector pin metadata survives project verification gates."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import ProjectManifest
from tests.verify_connector_return_distribution_support import create_project, gate_report

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
]


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("changed", (False, True))
def test_reviewed_pin_metadata_reaches_project_gates(
    tmp_path: Path, gate: str, changed: bool
) -> None:
    root = create_project(tmp_path / "repository", maximum_ratio=None, split_return=False)
    path = root / "examples/projects/controller/project.json"
    manifest = read_model(path, ProjectManifest)
    reviews = tuple(
        review.model_copy(
            update={
                "expected_pin_functions": {"4": "WRONG" if changed else "GND"},
                "expected_pin_electrical_types": {"4": "passive"},
            }
        )
        if review.reference == "J3"
        else review
        for review in manifest.connector_reviews
    )
    write_model(path, manifest.model_copy(update={"connector_reviews": reviews}))
    report = gate_report(gate, root, f"pin-metadata-{gate}-{changed}")
    coverage = report.connector_coverage
    assert coverage is not None
    assert (coverage.status == "COMPLETE") == (not changed)
    if changed:
        entry = next(item for item in coverage.entries if item.reference == "J3")
        assert any("expected function" in issue for issue in entry.issues)
