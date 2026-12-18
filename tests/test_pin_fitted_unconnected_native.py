"""Verify fitted unused-pin policy on native KiCad exports."""

import hashlib
import os
from pathlib import Path

import pytest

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
    pytest.mark.return_path_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
        reason="Requires pinned native KiCad images",
    ),
]


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_unused_pin_population(tmp_path: Path, version: str) -> None:
    source = (
        Path(__file__).parent
        / "fixtures/design_lint/generic-component-power-input/dnp-control.kicad_sch"
    ).read_bytes()
    assert hashlib.sha256(source).hexdigest() == (
        "3be52ef83ba54bf0f43bede043095afe42583319e9fd6fa19f17aba250cc3c81"
    )
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    result = execute_kicad_cli(image, ("kicad-cli", "version"), tmp_path, home_directory="version")
    assert result.returncode == 0 and result.stdout.strip() == version
    spec = PinConnectivityAnalysis(
        basis="Synthetic",
        rules=(
            PinRelationshipRule(
                id="unused",
                basis="Synthetic",
                topology="unconnected",
                pins=("U1.1",),
                require_fitted_components=True,
                require_complete_symbol_inventory=True,
            ),
        ),
    )
    for name, contents, expected in (
        ("dnp", source, "FAIL"),
        ("fitted", source.replace(b"(dnp yes)", b"(dnp no)"), "PASS"),
    ):
        schematic = tmp_path / f"{name}.kicad_sch"
        schematic.write_bytes(contents)
        output = tmp_path / f"{name}.xml"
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
            home_directory=name,
        )
        assert result.returncode == 0, result.stderr
        check = pin_relationship_checks(spec, read_netlist(output))[0]
        assert check.status == expected, check.detail
