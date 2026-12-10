"""Verify USB-C role-map loading retains exact source identity."""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from kicad_tooling.hwrepo.analysis_state_models import AnalysisPending
from kicad_tooling.hwrepo.contracts import write_model
from kicad_tooling.hwrepo.design_lint_project_contexts import usb_c_port_roster_context
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import (
    ComponentIdentity,
    ElectricalAnalysisContract,
    IgnoredChecks,
    ProjectConfig,
    ProjectKind,
    SchematicValidationContract,
)
from kicad_tooling.hwrepo.usb_c_ports import UsbCPortRosterSourceIdentity
from tests.electrical_usb_c_support import usb_c_requirement

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.connector_lint,
]


def test_inspection_context_loads_and_hashes_the_project_electrical_contract() -> None:
    with TemporaryDirectory(prefix="synthetic-usb-c-roster-") as temporary:
        root = Path(temporary).resolve()
        contract_path = root / "projects/synthetic-usb-c-ports/electrical.json"
        contract = ElectricalAnalysisContract(
            project_id="synthetic-usb-c-ports",
            ngspice_version="synthetic",
            grounding=AnalysisPending(reason="Synthetic grounding review pending."),
            power=AnalysisPending(reason="Synthetic power review pending."),
            high_frequency=AnalysisPending(reason="Synthetic frequency review pending."),
            usb_c=usb_c_requirement(),
        )
        contract_path.parent.mkdir(parents=True)
        write_model(contract_path, contract)
        source_sha256 = digest(contract_path)
        config = ProjectConfig(
            schema_version="1",
            kind=ProjectKind.SCHEMATIC,
            assurance_profile="development",
            not_for_manufacture=True,
            project_id="synthetic-usb-c-ports",
            component_identity=ComponentIdentity(required=False, part_ids=()),
            toolchain_id="synthetic-kicad-10",
            kicad_version="10.0.6",
            image="example.invalid/kicad@sha256:" + "c" * 64,
            project="projects/synthetic-usb-c-ports/design.kicad_pro",
            source_roots=(),
            required_inputs=(),
            validation=SchematicValidationContract(
                kind=ProjectKind.SCHEMATIC,
                expected_ignored_checks=IgnoredChecks(erc=(), drc=()),
            ),
            electrical="projects/synthetic-usb-c-ports/electrical.json",
        )

        context = usb_c_port_roster_context(root, config)

    assert context.state == "required"
    assert context.analysis == contract.usb_c
    assert context.source == UsbCPortRosterSourceIdentity(
        path="projects/synthetic-usb-c-ports/electrical.json",
        sha256=source_sha256,
    )
