"""Connector identity requirements survive project verification gates."""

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
@pytest.mark.parametrize("substituted", (False, True))
def test_reviewed_connector_identity_reaches_gates(
    tmp_path: Path, gate: str, substituted: bool
) -> None:
    root = create_project(tmp_path / "repository", maximum_ratio=None, split_return=False)
    path = root / "examples/projects/controller/project.json"
    manifest = read_model(path, ProjectManifest)
    reviews = tuple(
        review.model_copy(
            update={
                "expected_symbol": "Connector:USB_A",
                "expected_footprint": (
                    "Synthetic:Other"
                    if substituted and review.reference == "J3"
                    else "Synthetic:USB-A"
                ),
            }
        )
        for review in manifest.connector_reviews
    )
    write_model(path, manifest.model_copy(update={"connector_reviews": reviews}))
    report = gate_report(gate, root, f"identity-{gate}-{substituted}")
    coverage = report.connector_coverage
    assert coverage is not None
    assert (coverage.status == "COMPLETE") == (not substituted)
    if substituted:
        entry = next(item for item in coverage.entries if item.reference == "J3")
        assert any("native footprint" in issue for issue in entry.issues)
