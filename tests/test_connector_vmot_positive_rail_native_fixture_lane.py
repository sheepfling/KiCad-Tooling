"""Exact-version native regression for the VMOT connector-return alias."""

from __future__ import annotations

import json
import os

import pytest

from kicad_tooling.hwrepo.electrical import selected_config
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.template_checkout,
]


@pytest.mark.design_lint_rule(rule_id="connector.return_pin_on_positive_rail")
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="native connector fixtures run in the digest-pinned acceptance lane",
)
@pytest.mark.parametrize(
    ("project", "version"),
    (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5")),
)
def test_native_vmot_return_fault_and_signal_control_are_repeatable(
    hosted_reference_root,
    project: str,
    version: str,
) -> None:
    from kicad_tooling.ci_hosted import HostedLog, connector_return_vmot_fixture_lane

    root = hosted_reference_root
    config = selected_config(root, project)
    expected_image = PINNED_NATIVE_KICAD_IMAGES[version]
    assert config.kicad_version == version
    assert config.image == expected_image

    log = HostedLog(root, f"native-connector-vmot-{project}")
    connector_return_vmot_fixture_lane(
        root,
        project=project,
        image=expected_image,
        log=log,
    )
    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    prefix = "connector-return-vmot/"
    results = {
        item["stage"].removeprefix(prefix): item
        for item in events
        if item.get("stage", "").startswith(prefix)
    }

    assert set(results) == {
        "native-export",
        "return-vmot-positive-rail-fault",
        "return-vmot-positive-rail-control",
    }
    native = results["native-export"]
    assert native["status"] == "PASS"
    assert native["kicad_version"] == version
    assert native["image"] == expected_image
    fault = results["return-vmot-positive-rail-fault"]
    control = results["return-vmot-positive-rail-control"]
    assert fault["lint_status"] == "REVIEW"
    assert "connector.return_pin_on_positive_rail" in fault["findings"].split(",")
    assert {
        "J1.1: return assigned to VMOT",
        "J1.2: return assigned to VMOT",
    } <= set(fault["subjects"].split(";"))
    assert control["lint_status"] == "PASS"
    assert control["findings"] == "none"
    for result in (fault, control):
        assert result["status"] == "PASS"
        assert result["kicad_version"] == version
        assert result["image"] == expected_image
        assert result["repeatable"] == "true"
        assert result["normalized_netlist_sha256"] == result[
            "repeat_normalized_netlist_sha256"
        ]
