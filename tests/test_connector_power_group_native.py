"""Reviewed cross-connector return groups on pinned native exports."""

import hashlib
import os
import shutil
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate, source_matched_connector_pin_evidence
from kicad_tooling.hwrepo.connector_coverage_models import ConnectorReviewsDocument
from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.interface_catalog_models import InterfacesCatalog
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.validate import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

FIXTURES = Path(__file__).parent / "fixtures/design_lint"
USB = FIXTURES / "usb-threeport-peer-reference-native"
MAP = FIXTURES / "connector-return-distribution-gate"
HASHES = {
    "fault.kicad_sch": "2a4f7e61d8e3da0fa3be3c9717b7d04dcf3faf86778c11b7265653e32425cba5",
    "control.kicad_sch": "d2d5760a775c59fc8ab2ce10d9d765bea9620a7ec5c472fb9b0c6b4190d981d5",
}

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


def test_group_native_sources_are_pinned() -> None:
    for name, expected in HASHES.items():
        assert hashlib.sha256((USB / name).read_bytes()).hexdigest() == expected


@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="pinned native connector fixtures run in package acceptance",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_common_power_group(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    command = execute_kicad_cli(
        image, ("kicad-cli", "version"), tmp_path, home_directory=f"group-version-{version}"
    )
    assert command.returncode == 0
    assert command.stdout.strip() == version
    catalog = read_model(MAP / "interfaces.json", InterfacesCatalog)
    document = read_model(MAP / "connector-reviews.json", ConnectorReviewsDocument)
    reviews = tuple(
        review.model_copy(
            update={
                "expected_symbol": "Connector:USB_A",
                "expected_footprint": "Synthetic:USB-A",
                "require_group_common_power_domains": True,
                "power_domain_comparison_group": "shared-return",
                "power_domain_comparison_basis": "Synthetic reviewed common return",
                "power_domain_group_members": ("J1", "J2", "J3"),
            }
        )
        for review in document.connector_reviews
    )
    for name, expected in HASHES.items():
        assert hashlib.sha256((USB / name).read_bytes()).hexdigest() == expected
        source = tmp_path / name
        shutil.copyfile(USB / name, source)
        source.chmod(0o444)
        exports: list[NetlistContract] = []
        for run in ("first", "repeat"):
            output = tmp_path / f"{source.stem}-{run}.xml"
            command = execute_kicad_cli(
                image,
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
                home_directory=f"group-{version}-{source.stem}-{run}",
            )
            assert command.returncode == 0, command.model_dump_json(indent=2)
            exports.append(read_netlist(output))
        assert exports[0] == exports[1]
        observed = exports[0]
        report = evaluate(
            observed,
            tuple(item.id for item in catalog.interfaces),
            reviews,
            {item.id: item for item in catalog.interfaces},
            interface_catalog_sha256="a" * 64,
            inventory_review=document.inventory_review,
        )
        assert (report.status == "COMPLETE") == (name == "control.kicad_sch")
        changed_reviews = tuple(
            review.model_copy(update={"expected_footprint": "Synthetic:Other"})
            if review.reference == "J1"
            else review
            for review in reviews
        )
        changed = evaluate(
            observed,
            tuple(item.id for item in catalog.interfaces),
            changed_reviews,
            {item.id: item for item in catalog.interfaces},
            interface_catalog_sha256="a" * 64,
            inventory_review=document.inventory_review,
        )
        assert changed.status == "INCOMPLETE"
        assert any(
            "native footprint" in issue for entry in changed.entries for issue in entry.issues
        )
        if name == "fault.kicad_sch":
            assert any("spans native nets" in issue for e in report.entries for issue in e.issues)
            assert not source_matched_connector_pin_evidence(observed, report)
        else:
            assert source_matched_connector_pin_evidence(observed, report)
