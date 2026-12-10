"""Exact-version native coverage for missing connected pin-role metadata."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_connector_return_context import (
    prepare_connector_return_fixture_context,
)
from kicad_tooling.ci_hosted_connector_return_receipts import emit_connector_return_receipts
from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.hwrepo.casefold_mapping_lookup import lookup_unique_casefold
from kicad_tooling.hwrepo.connector_identity import native_pin_metadata_is_missing
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.electrical import grounding_checks, selected_config
from kicad_tooling.hwrepo.grounding_models import GroundDomain, GroundingAnalysis
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.netlist_pin_assignments import (
    netlist_pin_net_index,
    netlist_pin_nets_sorted,
)
from tests.native_fixture_support import assert_native_fixture_mounts
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
]

FIXTURE_ROOT = Path(__file__).parent / "fixtures/design_lint/grounding-return-pin-role-native"
FIXTURE_SOURCE_HASHES = {
    "fault": "5710869c7a487b11080d3dc6ee6549e34094d4e410d46ab4595b5771e8c9f5cb",
    "control": "7314cce7f98b730e424905ac3cf494057979c2531463699e4b301af20f85e4fb",
}


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_DB9_RETURN_CONTRACT_FIXTURES") != "1",
    reason="exact native grounding fixtures run in the digest-pinned acceptance lane",
)
@pytest.mark.parametrize(
    ("project", "version"),
    (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5")),
)
def test_native_return_component_pin_role_metadata_fault_and_control(
    tmp_path: Path, project: str, version: str
) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path,
        policy=DesignLintPolicy(),
        project_id=project,
        kicad_version=version,
        image=image,
    )
    config = selected_config(root, project)
    log = HostedLog(root, f"native-grounding-return-role-metadata-{project}")
    context = prepare_connector_return_fixture_context(
        root,
        project,
        config.image,
        log,
        case_names=("fault", "control"),
        stage_prefix="grounding-return-role-metadata",
        fixture_sources_by_case={
            case: FIXTURE_ROOT / f"{case}.kicad_sch" for case in ("fault", "control")
        },
        expected_source_hashes_by_case=FIXTURE_SOURCE_HASHES,
    )
    requirement = GroundingAnalysis(
        basis="Synthetic connector pinout declares its exact GND contact",
        domains=(GroundDomain(net="GND", pins=("J1.2",)),),
    )
    requirement_digest = hashlib.sha256(
        json.dumps(
            requirement.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()

    expected_role_status = {"fault": "FAIL", "control": "PASS"}
    for case, expected in expected_role_status.items():
        observed = context.observed_contracts[case, "first"]
        _assert_native_pin_evidence(observed, case)
        checks = {item.id: item for item in grounding_checks(requirement, observed)}
        assert checks["grounding/GND"].status == "PASS"
        assert checks["grounding/component-coverage"].status == "PASS"
        assert checks["grounding/return-pin-coverage"].status == "PASS"
        assert checks["grounding/return-component-pin-role-evidence"].status == expected
        statuses = {key: value.status for key, value in checks.items()}
        context.log.event(
            f"{context.stage_prefix}/contract-{case}",
            "PASS",
            project=project,
            kicad_version=version,
            image=context.pinned,
            source_sha256=context.source_hashes[case],
            netlist_sha256=context.netlist_hashes[case, "first"],
            repeat_netlist_sha256=context.netlist_hashes[case, "repeat"],
            normalized_netlist_sha256=context.normalized_netlist_hashes[case, "first"],
            repeat_normalized_netlist_sha256=context.normalized_netlist_hashes[case, "repeat"],
            grounding_contract_sha256=requirement_digest,
            contract_status=expected,
            role_coverage_status=expected,
            checks=";".join(f"{key}={value}" for key, value in sorted(statuses.items())),
            repeatable=str(
                context.normalized_netlist_hashes[case, "first"]
                == context.normalized_netlist_hashes[case, "repeat"]
            ).lower(),
        )

    emit_connector_return_receipts(context, {})
    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    prefix = "grounding-return-role-metadata/"
    results = {
        event["stage"]: event for event in events if event.get("stage", "").startswith(prefix)
    }
    assert set(results) == {
        "grounding-return-role-metadata/native-export",
        "grounding-return-role-metadata/fault",
        "grounding-return-role-metadata/control",
        "grounding-return-role-metadata/contract-fault",
        "grounding-return-role-metadata/contract-control",
    }
    native_export = results["grounding-return-role-metadata/native-export"]
    assert native_export["kicad_version"] == version
    assert native_export["source_hashes"].split(",") == [
        f"{case}:{FIXTURE_SOURCE_HASHES[case]}" for case in ("fault", "control")
    ]
    assert_native_fixture_mounts(root, native_export["command_receipt"])
    for case, expected in expected_role_status.items():
        result = results[f"grounding-return-role-metadata/contract-{case}"]
        assert result["status"] == "PASS"
        assert result["contract_status"] == expected
        assert result["repeatable"] == "true"


def _assert_native_pin_evidence(observed: NetlistContract, case: str) -> None:
    net_index = netlist_pin_net_index(observed)
    assert observed.component_pin_numbers["J1"] == ("1", "2")
    assert lookup_unique_casefold(observed.pin_functions, "J1.2") == "GND"
    assert netlist_pin_nets_sorted(net_index, "J1.1") == ("+3V3",)
    assert netlist_pin_nets_sorted(net_index, "J1.2") == ("GND",)
    actual_function = lookup_unique_casefold(observed.pin_functions, "J1.1")
    if case == "fault":
        assert native_pin_metadata_is_missing(actual_function)
    else:
        assert actual_function == "VDD"
