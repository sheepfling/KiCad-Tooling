"""Native PART_ID evidence for reviewed pin relationships."""

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_connector_peer_pin_metadata_open_part_id_fixture_sources import (
    CONNECTOR_PEER_PIN_METADATA_OPEN_PART_ID_SOURCE_HASHES,
)
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)
from kicad_tooling.hwrepo.pin_relationship_checks import pin_relationship_checks
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
        reason="Requires pinned native KiCad images",
    ),
]


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_part_id(tmp_path: Path, version: str) -> None:
    source = (
        Path(__file__).parent
        / "fixtures/design_lint/connector-peer-metadata-open-part-id-native/control.kicad_sch"
    ).read_bytes()
    expected = CONNECTOR_PEER_PIN_METADATA_OPEN_PART_ID_SOURCE_HASHES[
        "peer-pin-metadata-open-part-id-control"
    ]
    assert hashlib.sha256(source).hexdigest() == expected
    schematic = tmp_path / "control.kicad_sch"
    schematic.write_bytes(source)
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    result = execute_kicad_cli(image, ("kicad-cli", "version"), tmp_path, home_directory="version")
    assert result.returncode == 0 and result.stdout.strip() == version
    output = tmp_path / "control.xml"
    result = execute_kicad_cli(
        image,
        (
            "kicad-cli",
            "sch",
            "export",
            "netlist",
            "--format",
            "kicadxml",
            "-o",
            str(output),
            str(schematic),
        ),
        tmp_path,
        home_directory="export",
    )
    assert result.returncode == 0, result.stderr
    observed = read_netlist(output)
    for part_id, status in (("SYNTHETIC-PEER-001", "PASS"), ("OTHER", "FAIL")):
        spec = PinConnectivityAnalysis(
            basis="Synthetic",
            rules=(
                PinRelationshipRule(
                    id="part",
                    basis="Synthetic reviewed part",
                    topology="assigned",
                    pins=("J1.2",),
                    expected_component_part_ids={"J1": part_id},
                ),
            ),
        )
        (check,) = pin_relationship_checks(spec, observed)
        assert check.status == status, check.detail
