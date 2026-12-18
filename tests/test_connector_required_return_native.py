"""Pinned native exports for exact reviewed DB9 return contacts."""

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_connector_shared_return import (
    verify_required_return_export,
    verify_return_minimum_export,
)
from kicad_tooling.hwrepo.connector_coverage import evaluate as evaluate_coverage
from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
)
from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint_connectivity_snapshot import capture_connectivity_snapshot
from kicad_tooling.hwrepo.interface_catalog_models import InterfacePin, InterfaceRecord
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.return_path_lint]

FIXTURES = Path(__file__).parent / "fixtures/design_lint/four-port-db9-returns"
SOURCE_HASHES = {
    "fault": "8b54babacd735da898cbd477b641a57085ff03b74bf0d9aa665fc8625a36f65f",
    "control": "49e3bca48e79e4b46ce4eba8298026b5c730fca56b119a3ec407dfaafbcf54cd",
}


@pytest.mark.design_lint_rule(rule_id="connector.return_distribution")
@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="Requires pinned native KiCad images",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_exact_db9_return_contacts(tmp_path: Path, version: str):
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    result = execute_kicad_cli(image, ("kicad-cli", "version"), tmp_path, home_directory="version")
    assert result.returncode == 0 and result.stdout.strip() == version
    interface = InterfaceRecord(
        id="synthetic-db9",
        revision="synthetic-1",
        pins=tuple(
            InterfacePin(
                number=str(n),
                signal=f"Contact {n}",
                role="return" if n in (7, 9) else "signal",
                direction="bidirectional",
                voltage_domain="synthetic-domain",
                mating=f"Contact {n}",
                orientation="straight",
                mechanical_clearance="synthetic",
            )
            for n in range(1, 10)
        ),
    )
    reviews = tuple(
        ConnectorInterfaceReview(
            reference=f"J{n}",
            disposition="interface",
            interface_id="synthetic-db9",
            basis="Synthetic reviewed pinout",
            pin_map={str(i): str(i) for i in range(1, 10)},
        )
        for n in range(1, 5)
    )
    for case, split in (("control", False), ("fault", True)):
        source = FIXTURES / f"numeric-function-neutral-{case}.kicad_sch"
        assert hashlib.sha256(source.read_bytes()).hexdigest() == SOURCE_HASHES[case]
        local_source = tmp_path / f"{case}.kicad_sch"
        local_source.write_bytes(source.read_bytes())
        contracts = []
        for run in ("first", "repeat"):
            output = tmp_path / f"{case}.{run}.xml"
            command = execute_kicad_cli(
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
                    str(local_source),
                ),
                tmp_path,
                home_directory=f"{case}-{run}",
            )
            assert command.returncode == 0, command.stderr
            contracts.append(read_netlist(output))
        assert contracts[0] == contracts[1]
        observed = contracts[0]
        snapshot = capture_connectivity_snapshot(
            project_id="synthetic-db9",
            observed=observed,
            source_hashes={"fixture.kicad_sch": SOURCE_HASHES[case]},
            netlist_sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
            kicad_version=version,
            toolchain_image=image,
        )
        assert snapshot.coverage == "COMPLETE", snapshot.issue
        assert set(snapshot.pin_states) == {
            f"{reference}.{number}"
            for reference, numbers in observed.component_pin_numbers.items()
            for number in numbers
        }
        coverage = evaluate_coverage(
            observed,
            ("synthetic-db9",),
            reviews,
            interfaces={"synthetic-db9": interface},
            interface_catalog_path="catalog/synthetic.json",
            interface_catalog_sha256=hashlib.sha256(
                interface.model_dump_json().encode()
            ).hexdigest(),
            inventory_review=ConnectorInventoryReview(
                basis="Synthetic complete connector inventory"
            ),
        )
        coach = ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-db9",
            observed=observed,
            netlist_sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
        )
        verify_required_return_export(coach, coverage, split=split)
        verify_return_minimum_export(coach, coverage, split=split)
