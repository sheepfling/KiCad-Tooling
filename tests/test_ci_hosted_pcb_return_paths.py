"""Source-bound hosted PCB return fixture orchestration regressions."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from kicad_tooling.ci_hosted import HostedLog, pcb_return_fixture_lane
from kicad_tooling.hwrepo.electrical import selected_config
from tests.ci_hosted_pcb_return_capture_support import make_pcb_return_capture

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.return_path_lint,
    pytest.mark.template_checkout,
]


def test_pcb_return_fixture_checks_native_connectivity_zone_via_and_net_tie_evidence(
    hosted_reference_root: Path,
) -> None:

    config = selected_config(hosted_reference_root, "controller")
    observed_boards: list[Path] = []

    capture = make_pcb_return_capture(hosted_reference_root, config, observed_boards)

    log = HostedLog(hosted_reference_root, "native-pcb-fixture")
    with patch(
        "kicad_tooling.hwrepo.pcb_return_path_capture.capture_native_pcb_connectivity",
        side_effect=capture,
    ) as run_probe:
        pcb_return_fixture_lane(
            hosted_reference_root, project="controller", image=config.image, log=log
        )

    assert run_probe.call_count == 19
    assert len(observed_boards) == 19
    assert all(board.is_file() for board in observed_boards)
    events = [json.loads(line) for line in log.events.read_text().splitlines()]
    results = {
        event["stage"]: event
        for event in events
        if event["stage"].startswith("pcb-return-fixture/")
    }
    for fixture_id, connectivity in (
        ("alternate-layer-via", "connected"),
        ("via-layer-widths", "connected"),
        ("alternate-layer-open", "open"),
        ("zone-connected", "connected"),
        ("unstitched-planes", "open"),
        ("stitched-planes", "connected"),
        ("zone-unanchored-island", "connected"),
        ("zone-split", "open"),
        ("zone-through-hole-split", "open"),
        ("net-tie-connected", "connected"),
        ("net-tie-dnp", "open"),
        ("isolation-shared-net", "connected"),
        ("isolation-open", "connected"),
        ("isolation-bridged", "connected"),
        ("four-port-db9-return-control", "connected"),
        ("four-port-db9-return-connector-island", "open"),
        ("four-port-db9-return-single-open", "open"),
    ):
        result = results[f"pcb-return-fixture/{fixture_id}"]
        assert result["status"] == "PASS"
        assert result["kicad_version"] == config.kicad_version
        assert result["expected_connectivity"] == connectivity
        if fixture_id == "alternate-layer-via":
            assert result["via_identity_repeatable"] == "true"
        if fixture_id == "stitched-planes":
            assert result["plane_stitch_repeatable"] == "true"
            assert result["zone_layers"] == "F.Cu,B.Cu"
        if fixture_id.startswith("isolation-"):
            assert result["expected_isolation"] == (
                "separate"
                if fixture_id in {"isolation-open", "isolation-shared-net"}
                else "bridged"
            )
        assert (hosted_reference_root / result["receipt"]).is_relative_to(hosted_reference_root)
