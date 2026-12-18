"""Mapped contact assignment on pinned native exports."""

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
FAULT = FIXTURES / "connector-mapped-contact-assignment/fault.kicad_sch"
MAP = FIXTURES / "connector-return-distribution-gate"
HASHES = {
    "fault.kicad_sch": "aa398c19e5f43dfbdbd4b6565bb0e3651d1dafb5e1b43c51fe23f71f4f9d70a5",
    "control.kicad_sch": "d2d5760a775c59fc8ab2ce10d9d765bea9620a7ec5c472fb9b0c6b4190d981d5",
}

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


def test_assignment_native_sources_are_pinned() -> None:
    for name, expected in HASHES.items():
        assert (
            hashlib.sha256(
                (FAULT if name == "fault.kicad_sch" else USB / name).read_bytes()
            ).hexdigest()
            == expected
        )


@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="pinned native connector fixtures run in package acceptance",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_mapped_contact_assignment(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    command = execute_kicad_cli(
        image, ("kicad-cli", "version"), tmp_path, home_directory=f"assignment-version-{version}"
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
                "require_connected_mapped_contacts": True,
            }
        )
        for review in document.connector_reviews
    )
    for name, expected in HASHES.items():
        assert (
            hashlib.sha256(
                (FAULT if name == "fault.kicad_sch" else USB / name).read_bytes()
            ).hexdigest()
            == expected
        )
        source = tmp_path / name
        shutil.copyfile(FAULT if name == "fault.kicad_sch" else USB / name, source)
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
                home_directory=f"assignment-{version}-{source.stem}-{run}",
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
        if name == "fault.kicad_sch":
            assert any(
                "J3.4 mapped return requires one native net" in issue
                for e in report.entries
                for issue in e.issues
            )
            assert "J3.4" not in source_matched_connector_pin_evidence(observed, report)
        else:
            assert source_matched_connector_pin_evidence(observed, report)


@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="pinned native connector fixtures run in package acceptance",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_required_contact_no_connect_type(tmp_path: Path, version: str) -> None:
    control = (USB / "control.kicad_sch").read_bytes()
    assert hashlib.sha256(control).hexdigest() == HASHES["control.kicad_sch"]
    original = b"(pin passive line (at 0 5.08 270)"
    assert control.count(original) == 1
    source = tmp_path / "no-connect.kicad_sch"
    source.write_bytes(control.replace(original, b"(pin no_connect line (at 0 5.08 270)"))
    output = tmp_path / "no-connect.xml"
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
        home_directory=f"no-connect-{version}",
    )
    assert command.returncode == 0, command.model_dump_json(indent=2)
    observed = read_netlist(output)
    assert observed.pin_electrical_types.get("J1.4") == "no_connect"
    catalog = read_model(MAP / "interfaces.json", InterfacesCatalog)
    document = read_model(MAP / "connector-reviews.json", ConnectorReviewsDocument)
    reviews = tuple(
        review.model_copy(update={"require_connected_mapped_contacts": True})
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
    assert any("native no-connect electrical type" in issue for issue in entry.issues)
    assert "J1.4" not in source_matched_connector_pin_evidence(observed, report)
