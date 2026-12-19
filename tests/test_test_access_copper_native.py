"""Native KiCad controls for access-to-target copper continuity."""

import os
import shutil
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from kicad_tooling.hwrepo.pcb_return_path_capture import capture_native_pcb_connectivity_result
from kicad_tooling.hwrepo.pcb_test_access_models import (
    PcbAccessAnalysis,
    RequiredTestAccess,
)
from kicad_tooling.hwrepo.pcb_test_access_models import (
    TestAccessAnalysis as AccessAnalysis,
)
from kicad_tooling.hwrepo.pcb_test_access_models import (
    TestAccessCopperTarget as CopperTarget,
)
from kicad_tooling.hwrepo.pcb_test_access_models import (
    TestAccessEndpointRequirement as Endpoint,
)
from kicad_tooling.hwrepo.test_access_copper import test_access_copper_checks as copper_checks
from tests.support import reference_root

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.template_checkout,
    pytest.mark.native_kicad,
    pytest.mark.slow,
]


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_POWER_COPPER") != "1",
    reason="requires digest-pinned native KiCad Docker images",
)
@pytest.mark.parametrize(
    ("project", "version"), (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5"))
)
@pytest.mark.parametrize(("case", "expected"), (("control", "PASS"), ("open", "FAIL")))
def test_native_access_copper(
    tmp_path: Path, project: str, version: str, case: str, expected: str
) -> None:
    config = selected_config(reference_root(), project)
    assert config.kicad_version == version
    config = config.model_copy(update={"project": "board.kicad_pro"})
    fixture = Path(__file__).parent / "fixtures/power-path-copper"
    shutil.copyfile(fixture / f"{case}.kicad_pcb", tmp_path / "board.kicad_pcb")
    capture = capture_native_pcb_connectivity_result(tmp_path, config, tmp_path / "capture")
    assert capture.snapshot is not None, capture.command
    spec = AccessAnalysis(
        basis="Synthetic service access",
        pcb_accessibility=PcbAccessAnalysis(basis="Synthetic fitted pad"),
        decisions=(
            RequiredTestAccess(
                mode="required",
                id="load",
                basis="Synthetic load measurement",
                net="VLOAD",
                endpoints=(
                    Endpoint(
                        kind="test_point",
                        reference="FB1",
                        symbol="Device:FerriteBead",
                        footprint="Synthetic:0603",
                        pin="FB1.2",
                        electrical_type="passive",
                        copper_target=CopperTarget(
                            pin="U1.3", symbol="Synthetic:Controller", footprint="Synthetic:QFN"
                        ),
                    ),
                ),
            ),
        ),
    )
    rows = copper_checks(
        spec, read_netlist(fixture / "netlist.xml"), capture.snapshot, evidence_valid=True
    )
    assert rows[0].status == expected
