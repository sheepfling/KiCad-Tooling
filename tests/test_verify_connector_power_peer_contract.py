"""Reviewed board-side power pins reach project verification gates."""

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
@pytest.mark.parametrize("case", ("common", "split", "wrong-peer", "unnamed"))
def test_power_peer_reaches_project_gates(tmp_path: Path, gate: str, case: str) -> None:
    root = create_project(tmp_path / "repository", maximum_ratio=None, split_return=case == "split")
    path = root / "examples/projects/controller/project.json"
    manifest = read_model(path, ProjectManifest)
    reviews = tuple(
        review.model_copy(
            update={
                "require_external_power_peer": True,
                "require_named_power_peer_roles": True,
                "required_power_peer_pins": (
                    {}
                    if case == "unnamed"
                    else {"4": ("U1.2" if case == "wrong-peer" else "U1.3",)}
                ),
                "required_power_peer_components": {"1": ("U1",)} if case == "unnamed" else {},
            }
        )
        for review in manifest.connector_reviews
    )
    write_model(path, manifest.model_copy(update={"connector_reviews": reviews}))
    report = gate_report(gate, root, f"power-peer-{gate}-{case}")
    coverage = report.connector_coverage
    assert coverage is not None
    assert (coverage.status == "COMPLETE") == (case == "common")
    if case != "common":
        affected = ("J3",) if case == "split" else ("J1", "J2", "J3")
        for entry in coverage.entries:
            if entry.reference in affected:
                expected = "requires a named power peer" if case == "unnamed" else "reviewed set"
                assert any(expected in issue for issue in entry.issues)
