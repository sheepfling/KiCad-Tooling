"""Pinned native exports establish reviewed board-side power peer behavior."""

import hashlib
import os
import shutil
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate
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


def test_power_peer_native_sources_are_pinned() -> None:
    for name, expected in HASHES.items():
        assert hashlib.sha256((USB / name).read_bytes()).hexdigest() == expected


@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="pinned native connector fixtures run in package acceptance",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_power_peer_fault_and_control(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    command = execute_kicad_cli(
        image, ("kicad-cli", "version"), tmp_path, home_directory=f"power-peer-version-{version}"
    )
    assert command.returncode == 0
    assert command.stdout.strip() == version
    catalog = read_model(MAP / "interfaces.json", InterfacesCatalog)
    document = read_model(MAP / "connector-reviews.json", ConnectorReviewsDocument)
    reviews = tuple(
        review.model_copy(
            update={
                "require_external_power_peer": True,
                "require_named_power_peer_roles": True,
                "required_power_peer_pins": {"4": ("U1.3",)},
            }
        )
        for review in document.connector_reviews
    )
    for name, expected in HASHES.items():
        assert hashlib.sha256((USB / name).read_bytes()).hexdigest() == expected
        source = tmp_path / name
        shutil.copyfile(USB / name, source)
        source.chmod(0o444)
        observed_runs: list[NetlistContract] = []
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
                home_directory=f"power-peer-{version}-{source.stem}-{run}",
            )
            assert command.returncode == 0, command.model_dump_json(indent=2)
            observed_runs.append(read_netlist(output))
        assert observed_runs[0] == observed_runs[1]
        observed = observed_runs[0]
        report = evaluate(
            observed,
            tuple(item.id for item in catalog.interfaces),
            reviews,
            {item.id: item for item in catalog.interfaces},
        )
        entries = {entry.reference: entry for entry in report.entries}
        assert entries["J1"].status == "COVERED"
        assert entries["J2"].status == "COVERED"
        assert (entries["J3"].status == "COVERED") == (name == "control.kicad_sch")
        if name == "fault.kicad_sch":
            assert any("reviewed set u1.3" in issue for issue in entries["J3"].issues)
