"""Mapped connector assignment policy reaches project gates."""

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
@pytest.mark.parametrize("open_contact", (False, True))
def test_mapped_assignment_reaches_project_gates(
    tmp_path: Path, gate: str, open_contact: bool
) -> None:
    root = create_project(
        tmp_path / "repository", maximum_ratio=None, split_return=False, open_return=open_contact
    )
    path = root / "examples/projects/controller/project.json"
    manifest = read_model(path, ProjectManifest)
    reviews = tuple(
        review.model_copy(update={"require_connected_mapped_contacts": True})
        for review in manifest.connector_reviews
    )
    write_model(path, manifest.model_copy(update={"connector_reviews": reviews}))
    report = gate_report(gate, root, f"mapped-assignment-{gate}-{open_contact}")
    coverage = report.connector_coverage
    assert coverage is not None
    assert (coverage.status == "COMPLETE") == (not open_contact)
    if open_contact:
        entry = next(item for item in coverage.entries if item.reference == "J3")
        assert any("J3.4 mapped return requires one native net" in issue for issue in entry.issues)
