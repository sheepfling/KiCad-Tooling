"""Case-ambiguous interface IDs cannot establish connector coverage."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.connector_coverage import source_matched_connector_pin_evidence
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_connector_coverage import connector_coverage_from_project
from kicad_tooling.hwrepo.discovery import load_config
from kicad_tooling.hwrepo.governance_records import index_governance_records
from kicad_tooling.hwrepo.interface_catalog_models import InterfacesCatalog
from kicad_tooling.validate import read_netlist
from tests.design_lint_fixtures.connector_coverage import uart_header_interface
from tests.verify_connector_return_distribution_support import (
    create_project,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.interface_lint]


@pytest.mark.parametrize("duplicate", ("uart", "UART"))
def test_ambiguous_interface_id_is_excluded(duplicate: str) -> None:
    first = uart_header_interface("uart")
    second = uart_header_interface(duplicate)
    other = uart_header_interface("other")
    index = index_governance_records((first, second, other), "interface catalog")
    assert tuple(index.by_id) == ("other",)
    assert index.ambiguous_ids == frozenset({"uart"})
    assert index.issues


@pytest.mark.template_checkout
@pytest.mark.parametrize("duplicate", ("synthetic-usb-port", "SYNTHETIC-USB-PORT"))
def test_project_coverage_rejects_ambiguous_catalog(tmp_path: Path, duplicate: str) -> None:
    root = create_project(tmp_path / "repository", maximum_ratio=None, split_return=False)
    config = load_config(root, "examples/projects/controller/project.json")
    path = root / "catalog/interfaces.json"
    catalog = read_model(path, InterfacesCatalog)
    write_model(
        path,
        catalog.model_copy(
            update={
                "interfaces": (
                    *catalog.interfaces,
                    catalog.interfaces[0].model_copy(update={"id": duplicate}),
                )
            }
        ),
    )
    netlist = root / "build/connector-return-distribution.xml"
    observed = read_netlist(netlist)
    report = connector_coverage_from_project(root, config, observed)
    assert report.status == "INCOMPLETE"
    assert any("duplicate id" in issue for issue in report.catalog_issues)
    assert not source_matched_connector_pin_evidence(observed, report)
