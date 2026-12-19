"""Pinned native evidence for the mapped crystal-network check."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from types import MappingProxyType

import pytest

from kicad_tooling.ci_hosted_component_lint import component_lint_fixture_lane
from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.hwrepo.crystal_drive_level import CrystalDriveLevel
from kicad_tooling.hwrepo.crystal_startup_margin import CrystalStartupMargin
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.native_fixture_support import assert_native_fixture_mounts
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)
from tests.test_crystal_networks import crystal_map

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint]

RULE_ID = "oscillator.crystal_load_network_mismatch"
FIXTURES = MappingProxyType(
    {
        "control": "crystal-network-native/control.kicad_sch",
        "custom-reference-fault": "crystal-network-native/custom-reference-fault.kicad_sch",
        "value-fault": "crystal-network-native/value-fault.kicad_sch",
        "node-fault": "crystal-network-native/node-fault.kicad_sch",
        "bridge-fault": "crystal-network-native/bridge-fault.kicad_sch",
        "unknown-bridge-fault": "crystal-network-native/unknown-bridge-fault.kicad_sch",
    }
)
EXPECTED_SOURCE_HASHES = MappingProxyType(
    {
        "custom-reference-fault": "b99817056b4a59de6615ec03237bd84a3cfa892d4e0210399ea96b0ae4f077b4",
        "control": "464c0f6bb339045a2fe3ed4aab486d21413f11feb2ea4eabf3e8c88812dd7411",
        "value-fault": "88b5b65a69a379418ac5f8913b5e049293776e94b96c064a03db38d5dc29d007",
        "node-fault": "46d85dfb093de017acf86b0dd6cf3fd91f4414b0ddafd7cc2792724492bf55b4",
        "unknown-bridge-fault": "5ba9fa1c20105d86df182e090e5b7f2c5df1530d8324e8c1caf431018e58e167",
        "bridge-fault": "f00a542d7cce7d0e4c1213307a0a63241d2ba1220551c1988020ed1f1b394b3f",
    }
)
EXPECTED_SUBJECTS = MappingProxyType(
    {
        "control": None,
        "custom-reference-fault": "U1: mapped crystal load network",
        "value-fault": "U1: mapped crystal load network",
        "node-fault": "U1: mapped crystal load network",
        "unknown-bridge-fault": "U1: mapped crystal load network",
        "bridge-fault": "U1: mapped crystal load network",
    }
)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CRYSTAL_NETWORK_FIXTURES") != "1",
    reason="native crystal-network fixtures run in the digest-pinned acceptance lane",
)
@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
def test_native_crystal_network_faults_and_control_are_source_bound(
    tmp_path: Path,
    version: str,
) -> None:
    fixture_root = Path(__file__).parent / "fixtures/design_lint"
    for case, relative in FIXTURES.items():
        assert (
            hashlib.sha256((fixture_root / relative).read_bytes()).hexdigest()
            == (EXPECTED_SOURCE_HASHES[case])
        )

    mapping = crystal_map()
    (network,) = mapping.networks
    first, second = network.load_capacitors
    network = network.model_copy(
        update={
            "drive_level": CrystalDriveLevel(
                maximum_motional_current_rms_a=0.001,
                maximum_crystal_esr_ohms=50,
                allowable_drive_w=0.0001,
                maximum_utilization_fraction=1,
                conditions="Synthetic operating range",
                basis="Synthetic characterization",
            ),
            "startup_margin": CrystalStartupMargin(
                minimum_negative_resistance_magnitude_ohms=500,
                maximum_crystal_esr_ohms=100,
                minimum_margin_ratio=5,
                conditions="Synthetic operating range",
                basis="Synthetic characterization",
            ),
            "expected_oscillator_part_id": "SYNTHETIC-U1",
            "expected_resonator_part_id": "SYNTHETIC-Y1",
            "expected_oscillator_input_function": "XTAL_IN",
            "expected_oscillator_output_function": "XTAL_OUT",
            "load_capacitors": (
                first.model_copy(
                    update={"oscillator_node": "input", "expected_part_id": "SYNTHETIC-C1"}
                ),
                second.model_copy(
                    update={"oscillator_node": "output", "expected_part_id": "SYNTHETIC-C2"}
                ),
            ),
        }
    )
    policy = DesignLintPolicy(
        crystal_network_map=mapping.model_copy(update={"networks": (network,)})
    )
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path,
        policy,
        project_id="controller",
        kicad_version=version,
        image=image,
    )
    log = HostedLog(root, f"native-crystal-network-{version}")
    reports = component_lint_fixture_lane(
        root,
        project="controller",
        image=image,
        log=log,
        fixture_prefix="crystal-network-fixture",
        project_id_prefix="synthetic-crystal-network",
        rule_id=RULE_ID,
        fixtures=FIXTURES,
        expected_subjects=EXPECTED_SUBJECTS,
        policy=policy,
    )

    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    results = {
        event["stage"]: event
        for event in events
        if "crystal-network-fixture/" in event.get("stage", "")
    }
    assert set(results) == {
        "crystal-network-fixture/native-export",
        "crystal-network-fixture/control",
        "crystal-network-fixture/custom-reference-fault",
        "crystal-network-fixture/value-fault",
        "crystal-network-fixture/node-fault",
        "crystal-network-fixture/bridge-fault",
        "crystal-network-fixture/unknown-bridge-fault",
    }
    native = results["crystal-network-fixture/native-export"]
    assert native["status"] == "PASS"
    assert native["kicad_version"] == version
    assert native["image"] == image
    assert native["source_hashes"] == ",".join(
        f"{case}:{EXPECTED_SOURCE_HASHES[case]}" for case in FIXTURES
    )
    assert_native_fixture_mounts(root, native["command_receipt"])

    control = reports["control"].crystal_network_coverage
    assert control.status == "COMPLETE"
    assert control.netlist_sha256 == reports["control"].netlist_sha256
    entry = control.entries[0]
    assert entry.calculated_drive_power_w == 0.00005
    assert entry.calculated_startup_margin_ratio == 5
    assert entry.observed_oscillator_functions == {"U1.1": "XTAL_IN", "U1.2": "XTAL_OUT"}
    assert (
        entry.observed_part_ids
        == entry.expected_part_ids
        == {ref: f"SYNTHETIC-{ref}" for ref in ("U1", "Y1", "C1", "C2")}
    )
    assert entry.node_nets["U1.1"] == ("OSC_IN",)
    assert entry.node_nets["U1.2"] == ("OSC_OUT",)
    assert entry.capacitance_pf == {"C1": 18, "C2": 18}
    value_fault = reports["value-fault"].crystal_network_coverage.entries[0]
    assert value_fault.status == "OUT_OF_RANGE"
    assert value_fault.capacitance_pf["C2"] == 47
    node_fault = reports["node-fault"].crystal_network_coverage.entries[0]
    assert node_fault.status == "INCOMPLETE"
    assert node_fault.node_nets["C2.1"] == ("OSC_IN",)
    assert node_fault.capacitor_oscillator_nodes == {"C1": "input", "C2": "output"}
    assert any(
        "C2 signal pin must connect to the oscillator output" in issue
        for issue in node_fault.issues
    )
    bridge_fault = reports["bridge-fault"].crystal_network_coverage.entries[0]
    assert bridge_fault.status == "INCOMPLETE"
    assert bridge_fault.extra_capacitor_references == ("C3",)
    assert bridge_fault.extra_capacitor_pin_nets["C3"] == (
        "C3.1 -> OSC_IN",
        "C3.2 -> OSC_OUT",
    )

    unknown = reports["unknown-bridge-fault"].crystal_network_coverage.entries[0]
    assert unknown.status == "INCOMPLETE"
    assert unknown.extra_capacitor_references == ("C3",)
    assert unknown.extra_capacitor_pin_nets == bridge_fault.extra_capacitor_pin_nets

    custom = reports["custom-reference-fault"].crystal_network_coverage.entries[0]
    assert custom.status == "INCOMPLETE"
    assert custom.extra_capacitor_references == ("X3",)

    for case in FIXTURES:
        result = results[f"crystal-network-fixture/{case}"]
        assert result["status"] == "PASS"
        assert result["kicad_version"] == version
        assert result["image"] == image
        assert result["source_sha256"] == EXPECTED_SOURCE_HASHES[case]
        assert result["erc_errors"] == "none"
        assert result["repeatable"] == "true"
        assert result["normalized_netlist_sha256"] == result["repeat_normalized_netlist_sha256"]
        assert result["normalized_erc_sha256"] == result["repeat_normalized_erc_sha256"]
