"""Cross-connector power-domain separation reaches project gates."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import InterfacesCatalog, ProjectManifest
from tests.verify_connector_return_distribution_support import create_project, gate_report

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
]


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("distinct", (False, True))
def test_reviewed_domain_separation_reaches_gates(
    tmp_path: Path, gate: str, distinct: bool
) -> None:
    root = create_project(tmp_path / "repository", maximum_ratio=None, split_return=False)
    manifest_path = root / "examples/projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    catalog_path = root / "catalog/interfaces.json"
    catalog = read_model(catalog_path, InterfacesCatalog)
    original = catalog.interfaces[0]
    isolated = original.model_copy(
        update={
            "id": "synthetic-isolated",
            "pins": tuple(
                pin.model_copy(update={"voltage_domain": "isolated return"})
                if pin.number == "4" and distinct
                else pin
                for pin in original.pins
            ),
        }
    )
    write_model(catalog_path, catalog.model_copy(update={"interfaces": (original, isolated)}))
    reviews = tuple(
        review.model_copy(
            update={
                "interface_id": isolated.id if review.reference == "J3" else original.id,
                "require_separate_power_domains": True,
                "power_domain_comparison_group": "reviewed-domains",
                "power_domain_comparison_basis": "Synthetic domain separation",
                "power_domain_group_members": ("J1", "J2", "J3"),
            }
        )
        for review in manifest.connector_reviews
    )
    write_model(
        manifest_path,
        manifest.model_copy(
            update={"interfaces": (original.id, isolated.id), "connector_reviews": reviews}
        ),
    )
    report = gate_report(gate, root, f"domain-group-{gate}-{distinct}")
    coverage = report.connector_coverage
    assert coverage is not None
    assert (coverage.status == "COMPLETE") == (not distinct)
    if distinct:
        assert any(
            "joins reviewed domains" in issue
            for entry in coverage.entries
            for issue in entry.issues
        )
