"""Exact KiCad export evidence for the mapped-other named-rail heuristic."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_connector_return_fixture_sources import (
    CONNECTOR_RETURN_FIXTURE_SOURCE_HASHES,
    connector_return_fixture_sources,
)
from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.hwrepo.contracts import model_json_bytes
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.models import ContractCoachReport
from tests.connector_mapped_interface_support import interface_catalog_source_identity
from tests.design_lint_fixtures.connector_mapped_other_named_rail import (
    native_return_board_coverage,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.power_lint,
    pytest.mark.return_path_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
]

RULE_ID = "connector.mapped_interface_other_named_rail"
FIXTURE_CASES = ("ret-control", "vmot-rail", "vminus-rail")
EXPECTED_NET_NAMES = {"ret-control": "RET", "vmot-rail": "VMOT", "vminus-rail": "V-"}


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="exact-version native connector fixtures run in package acceptance",
)
@pytest.mark.parametrize(
    ("project", "version"), (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5"))
)
def test_native_named_rail_labels_are_reviewed_and_role_control_is_clean(
    tmp_path: Path,
    project: str,
    version: str,
) -> None:
    from kicad_tooling.ci_hosted_connector_return_context import (
        prepare_connector_return_fixture_context,
    )
    from tests.native_fixture_support import assert_native_fixture_mounts
    from tests.synthetic_design_lint_project import (
        PINNED_NATIVE_KICAD_IMAGES,
        synthetic_design_lint_project,
    )

    fixture_root = Path(__file__).resolve().parent / "fixtures/design_lint"
    fixture_sources = connector_return_fixture_sources(fixture_root)
    expected_source_hashes = {
        "ret-control": "7fb0e168dcf55270162327d4480c3dec21dac3c5c80cfc4fe9d3a7f3c3d70efa",
        "vmot-rail": "b8f6402249d6eb69b311366fc6c37192e2c0bd430c787fbe765c8d9f5f48a694",
        "vminus-rail": "e8409c1cd2d25ef00762a4379ae58b3bc69a9be373e32c57dc94742601097478",
    }
    for fixture_case, expected_hash in expected_source_hashes.items():
        source = fixture_sources[fixture_case]
        assert source == fixture_root / "four-port-db9-returns" / f"{fixture_case}.kicad_sch"
        assert hashlib.sha256(source.read_bytes()).hexdigest() == expected_hash
        assert CONNECTOR_RETURN_FIXTURE_SOURCE_HASHES[fixture_case] == expected_hash

    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path,
        DesignLintPolicy(),
        project_id=project,
        kicad_version=version,
        image=image,
    )
    config = selected_config(root, project)
    assert (config.kicad_version, config.image) == (version, image)

    log = HostedLog(root, f"native-mapped-other-named-rail-{project}")
    context = prepare_connector_return_fixture_context(
        root,
        project=project,
        image=config.image,
        log=log,
        case_names=FIXTURE_CASES,
        stage_prefix="mapped-other-named-rail-native",
    )
    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    native_events = tuple(
        item
        for item in events
        if item.get("stage") == "mapped-other-named-rail-native/native-export"
    )
    assert tuple(item["status"] for item in native_events) == ("START", "PASS")
    assert native_events[-1]["kicad_version"] == version
    assert context.source_hashes == expected_source_hashes
    assert_native_fixture_mounts(root, native_events[-1]["command_receipt"])

    for fixture_case, net_name in EXPECTED_NET_NAMES.items():
        observed = context.observed_contracts[fixture_case, "first"]
        assert "7" in observed.component_pin_numbers["J1"]
        assert observed.pin_functions["J1.7"] == "7"
        assert (
            context.normalized_netlist_hashes[fixture_case, "first"]
            == (context.normalized_netlist_hashes[fixture_case, "repeat"])
        )
        assert observed.nets[net_name].count("J1.7") == 1

        fault_coverage = native_return_board_coverage(observed, other_pins=frozenset({"J1.7"}))
        control_coverage = native_return_board_coverage(observed)
        assert fault_coverage.status == control_coverage.status == "COMPLETE"
        assert fault_coverage.interface_catalog_path is not None
        assert fault_coverage.interface_catalog_sha256 is not None
        assert control_coverage.interface_catalog_path is not None
        assert control_coverage.interface_catalog_sha256 is not None
        netlist_sha256 = hashlib.sha256(model_json_bytes(observed)).hexdigest()
        coach = ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-native-mapped-other-rail",
            observed=observed,
            netlist_sha256=netlist_sha256,
        )
        fault = evaluate(
            coach.project_id,
            coach,
            DesignLintPolicy(),
            connector_coverage=fault_coverage,
            current_interface_catalog_source_identity=interface_catalog_source_identity(
                fault_coverage
            ),
        )
        control = evaluate(
            coach.project_id,
            coach,
            DesignLintPolicy(),
            connector_coverage=control_coverage,
            current_interface_catalog_source_identity=interface_catalog_source_identity(
                control_coverage
            ),
        )
        fault_findings = tuple(item for item in fault.findings if item.rule_id == RULE_ID)
        control_findings = tuple(item for item in control.findings if item.rule_id == RULE_ID)
        assert len(fault_findings) == 1
        assert fault_findings[0].evidence["component_pin"] == ("J1.7",)
        assert fault_findings[0].evidence["assigned_nets"] == (net_name,)
        assert not control_findings
