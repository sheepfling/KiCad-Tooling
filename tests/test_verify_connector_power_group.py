"""Reviewed common power domains remain visible at project verification gates."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import ProjectManifest
from tests.verify_connector_return_distribution_support import create_project, gate_report

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
]


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("case", ("common", "split", "removed-member"))
def test_common_power_group_reaches_project_gates(tmp_path: Path, gate: str, case: str) -> None:
    root = create_project(tmp_path / "repository", maximum_ratio=None, split_return=case == "split")
    path = root / "examples/projects/controller/project.json"
    manifest = read_model(path, ProjectManifest)
    reviews = tuple(
        review.model_copy(
            update={}
            if case == "removed-member" and review.reference == "J3"
            else {
                "require_group_common_power_domains": True,
                "power_domain_comparison_group": "shared-return",
                "power_domain_comparison_basis": "Synthetic reviewed common return",
                "power_domain_group_members": ("J1", "J2", "J3"),
            }
        )
        for review in manifest.connector_reviews
    )
    write_model(path, manifest.model_copy(update={"connector_reviews": reviews}))
    report = gate_report(gate, root, f"power-group-{gate}-{case}")
    coverage = report.connector_coverage
    assert coverage is not None
    assert (coverage.status == "COMPLETE") == (case == "common")
    if case == "split":
        assert all(
            any(
                "return domain synthetic board return spans native nets" in issue
                for issue in e.issues
            )
            for e in coverage.entries
        )
    if case == "removed-member":
        assert any(
            "members differ from review" in issue
            for entry in coverage.entries
            for issue in entry.issues
        )
