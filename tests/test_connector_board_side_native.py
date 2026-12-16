"""Native fault/control for mapped connector contacts without a board endpoint."""

from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate as connector_coverage
from kicad_tooling.hwrepo.connector_coverage_models import ConnectorReviewsDocument
from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.interface_catalog_models import InterfacesCatalog
from kicad_tooling.validate import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

RULE_ID = "connector.board_side_endpoint_missing"
FIXTURES = Path(__file__).parent / "fixtures/design_lint"
USB = FIXTURES / "usb-threeport-peer-reference-native"
MAP = FIXTURES / "connector-return-distribution-gate"
HASHES = {
    "fault.kicad_sch": "2a4f7e61d8e3da0fa3be3c9717b7d04dcf3faf86778c11b7265653e32425cba5",
    "control.kicad_sch": "d2d5760a775c59fc8ab2ce10d9d765bea9620a7ec5c472fb9b0c6b4190d981d5",
}
MAP_HASHES = {
    "interfaces.json": "e3e1c81d8f62fdf4b35bba6c334a0c34e11cd67ca77fc872e8357b519005be79",
    "connector-reviews.json": "2713fdedff91b074c817ee3072eec760348c55e3efc9954cad766edaf48f1ac5",
}

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_board_side_native_inputs_are_pinned() -> None:
    assert {name: _sha(USB / name) for name in HASHES} == HASHES
    assert {name: _sha(MAP / name) for name in MAP_HASHES} == MAP_HASHES


@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="pinned native connector fixtures run in package acceptance",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_board_side_fault_and_control(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    work = tmp_path / version
    work.mkdir()
    command = execute_kicad_cli(
        image, ("kicad-cli", "version"), work, home_directory=f"board-side-version-{version}"
    )
    assert command.returncode == 0
    assert command.stdout.strip() == version
    catalog = read_model(MAP / "interfaces.json", InterfacesCatalog)
    reviews = read_model(MAP / "connector-reviews.json", ConnectorReviewsDocument)
    findings = {}
    for name, expected_hash in HASHES.items():
        assert _sha(USB / name) == expected_hash
        source = work / name
        shutil.copyfile(USB / name, source)
        source.chmod(0o444)
        exports = []
        for run in ("first", "repeat"):
            output = work / f"{source.stem}-{run}.xml"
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
                work,
                home_directory=f"board-side-{version}-{source.stem}-{run}",
            )
            assert command.returncode == 0, command.model_dump_json(indent=2)
            exports.append((read_netlist(output), _sha(output)))
        assert exports[0][0] == exports[1][0]
        observed, netlist_hash = exports[0]
        coverage = connector_coverage(
            observed,
            tuple(item.id for item in catalog.interfaces),
            reviews.connector_reviews,
            interfaces={item.id: item for item in catalog.interfaces},
            interface_catalog_path="catalog/interfaces.json",
            interface_catalog_sha256=MAP_HASHES["interfaces.json"],
            inventory_review=reviews.inventory_review,
        )
        assert coverage.status == "COMPLETE"
        project = f"synthetic-board-side-{source.stem}"
        coach = ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id=project,
            observed=observed,
            netlist_sha256=netlist_hash,
        )
        report = evaluate(project, coach, DesignLintPolicy(), connector_coverage=coverage)
        findings[name] = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert len(findings["fault.kicad_sch"]) == 1
    finding = findings["fault.kicad_sch"][0]
    assert finding.mode == "review"
    assert finding.evidence["contact"] == ("J3.4",)
    assert finding.evidence["net"] == ("USB3_GND",)
    assert findings["control.kicad_sch"] == ()
