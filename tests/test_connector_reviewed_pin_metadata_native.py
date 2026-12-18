"""Check reviewed connector pin metadata against pinned KiCad exports."""

import hashlib
import os
import shutil
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate, source_matched_connector_pin_evidence
from kicad_tooling.hwrepo.connector_coverage_models import ConnectorReviewsDocument
from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.interface_catalog_models import InterfacesCatalog
from kicad_tooling.validate import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

FIXTURES = Path(__file__).parent / "fixtures/design_lint"
CONTROL = FIXTURES / "usb-threeport-peer-reference-native/control.kicad_sch"
MAP = FIXTURES / "connector-return-distribution-gate"
CONTROL_SHA256 = "d2d5760a775c59fc8ab2ce10d9d765bea9620a7ec5c472fb9b0c6b4190d981d5"

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.interface_lint]


@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="pinned native connector fixtures run in package acceptance",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_reviewed_pin_metadata(tmp_path: Path, version: str) -> None:
    assert hashlib.sha256(CONTROL.read_bytes()).hexdigest() == CONTROL_SHA256
    source = tmp_path / "control.kicad_sch"
    shutil.copyfile(CONTROL, source)
    source.chmod(0o444)
    output = tmp_path / "control.xml"
    command = execute_kicad_cli(
        PINNED_NATIVE_KICAD_IMAGES[version],
        (
            "kicad-cli",
            "sch",
            "export",
            "netlist",
            "--format",
            "kicadxml",
            "--output",
            str(output),
            str(source),
        ),
        tmp_path,
        home_directory=f"reviewed-metadata-{version}",
    )
    assert command.returncode == 0, command.model_dump_json(indent=2)
    observed = read_netlist(output)
    catalog = read_model(MAP / "interfaces.json", InterfacesCatalog)
    document = read_model(MAP / "connector-reviews.json", ConnectorReviewsDocument)
    for expected in ("GND", "WRONG"):
        reviews = tuple(
            review.model_copy(
                update={
                    "expected_pin_functions": {"4": expected},
                    "expected_pin_electrical_types": {"4": "passive"},
                }
            )
            if review.reference == "J1"
            else review
            for review in document.connector_reviews
        )
        report = evaluate(
            observed,
            tuple(item.id for item in catalog.interfaces),
            reviews,
            {item.id: item for item in catalog.interfaces},
            interface_catalog_sha256="a" * 64,
            inventory_review=document.inventory_review,
        )
        entry = next(item for item in report.entries if item.reference == "J1")
        assert (entry.status == "COVERED") == (expected == "GND")
        assert ("J1.4" in source_matched_connector_pin_evidence(observed, report)) == (
            expected == "GND"
        )
