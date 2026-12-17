"""Digest-pinned native acceptance for synthetic rating lint themes."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted import HostedLog, component_rating_fixtures_lane
from kicad_tooling.hwrepo.electrical import selected_config
from tests.capacitor_leakage_native_support import assert_capacitor_leakage_events
from tests.capacitor_short_native_support import (
    assert_capacitor_discharge_events,
    assert_capacitor_initial_voltage_events,
    assert_capacitor_short_events,
)
from tests.charge_bypass_native_support import assert_capacitor_bypass_events
from tests.connector_contact_voltage_native_support import assert_contact_voltage_events
from tests.fuse_rating_native_support import assert_fuse_rating_events
from tests.ripple_spectrum_native_support import assert_ripple_spectrum_events
from tests.support import reference_root

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
]


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_COMPONENT_RATING_FIXTURES") != "1",
    reason="native component rating fixtures run in the digest-pinned package acceptance lane",
)
def test_component_and_connector_rating_controls_export_repeatably(tmp_path: Path) -> None:
    repository = Path(__file__).resolve().parents[1]
    root = tmp_path / "reference"
    shutil.copytree(
        reference_root(),
        root,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(".git", "build", "__pycache__"),
    )
    expected_versions = {"controller": "10.0.0", "raspberry-pi-status-led": "10.0.5"}
    expected_images = {
        "controller": "ghcr.io/kicad/kicad:10.0.0@sha256:9549d3a08e0822f9434a9eda0782c812451ab4a733c73535f9e8beed42039bc3",
        "raspberry-pi-status-led": "ghcr.io/kicad/kicad:10.0.5@sha256:fdcfa0e8d41f640d16edfb28e027fe8862ab31af9e45dcacbc662cec5c916e4c",
    }
    fixture = (
        repository / "tests/fixtures/design_lint/component-voltage-ratings/rating-control.kicad_sch"
    )
    power_fixture = (
        repository / "tests/fixtures/design_lint/component-voltage-ratings/power-control.kicad_sch"
    )
    contact_fixture = (
        repository
        / "tests/fixtures/design_lint/component-voltage-ratings/contact-control.kicad_sch"
    )
    mosfet_fixture = repository / "tests/fixtures/design_lint/mosfet-stress/mosfet.kicad_sch"
    expected_fixture_sha256 = "c3dd7c1e551613664c776875e217d7580238d04f5f40fe093ff6a86b1fa82af0"
    expected_power_fixture_sha256 = (
        "0c3f36df5ce9601d5424a9928da7c13b07199c95a4c80e9c59675c96618beba1"
    )
    expected_contact_fixture_sha256 = (
        "a210495b6df2c7f43ca4d44361c6be6f022d31116dbd4efa200c76faf03f3182"
    )
    expected_mosfet_fixture_sha256 = (
        "92e70feba1b173c5cbcf8bf2bc9d820be1f7bf1116448e76b072da0b7d1119b6"
    )
    assert hashlib.sha256(fixture.read_bytes()).hexdigest() == expected_fixture_sha256
    assert hashlib.sha256(power_fixture.read_bytes()).hexdigest() == expected_power_fixture_sha256
    assert (
        hashlib.sha256(contact_fixture.read_bytes()).hexdigest() == expected_contact_fixture_sha256
    )
    assert hashlib.sha256(mosfet_fixture.read_bytes()).hexdigest() == expected_mosfet_fixture_sha256
    normalized_hashes: dict[str, str] = {}
    power_normalized_hashes: dict[str, str] = {}
    contact_normalized_hashes: dict[str, str] = {}
    mosfet_normalized_hashes: dict[str, str] = {}
    for project, version in expected_versions.items():
        config = selected_config(root, project)
        assert config.kicad_version == version
        assert config.image == expected_images[project]
        log = HostedLog(root, f"native-component-rating-{project}")
        component_rating_fixtures_lane(root, project=project, image=config.image, log=log)
        events = tuple(json.loads(line) for line in log.events.read_text().splitlines())
        assert_fuse_rating_events(events, repository, version, config.image)
        assert_capacitor_bypass_events(events, version, config.image)
        results = {
            item["stage"]: item
            for item in events
            if item.get("stage", "").startswith("component-voltage-rating-fixture/")
        }
        series = {
            item["stage"]: item
            for item in events
            if item.get("stage", "").startswith("capacitor-series-fixture/")
        }
        assert set(series) == {"capacitor-series-fixture/control", "capacitor-series-fixture/fault"}
        for case, expected in (("control", "PASS"), ("fault", "FAIL")):
            row = series[f"capacitor-series-fixture/{case}"]
            assert row["status"] == "PASS"
            assert row["sharing_status"] == expected
            assert (
                row["fixture_sha256"]
                == "48b150482762badaa3e71d352986ee8805f6a64df4674bd663f06ae2bf80c01a"
            )
            assert row["kicad_version"] == version
            assert row["image"] == expected_images[project]
        assert set(results) == {
            "component-voltage-rating-fixture/native-export",
            "component-voltage-rating-fixture/control",
            "component-voltage-rating-fixture/over-limit-fault",
            "component-voltage-rating-fixture/reverse-control",
            "component-voltage-rating-fixture/reverse-fault",
            "component-voltage-rating-fixture/derated-control",
            "component-voltage-rating-fixture/derated-fault",
            "component-voltage-rating-fixture/ripple-control",
            "component-voltage-rating-fixture/ripple-fault",
            "component-voltage-rating-fixture/ripple-loss-control",
            "component-voltage-rating-fixture/ripple-loss-fault",
            "component-voltage-rating-fixture/ripple-spectrum-control",
            "component-voltage-rating-fixture/ripple-spectrum-fault",
            "component-voltage-rating-fixture/transient-control",
            "component-voltage-rating-fixture/transient-fault",
            "component-voltage-rating-fixture/charging-control",
            "component-voltage-rating-fixture/charging-fault",
            "component-voltage-rating-fixture/hold-up-control",
            "component-voltage-rating-fixture/hold-up-fault",
            "component-voltage-rating-fixture/constant-power-control",
            "component-voltage-rating-fixture/constant-power-fault",
        }
        native = results["component-voltage-rating-fixture/native-export"]
        assert native["status"] == "PASS"
        assert native["fixture_sha256"] == expected_fixture_sha256
        assert native["kicad_version"] == version
        assert native["image"] == expected_images[project]
        assert native["repeatable"] == "true"
        assert native["repeatability_basis"] == "normalized_netlist_and_erc"
        assert native["normalized_netlist_sha256"] == native["repeat_normalized_netlist_sha256"]
        assert native["normalized_erc_sha256"] == native["repeat_normalized_erc_sha256"]
        assert native["native_erc_error_types"] == "none"
        normalized_hashes[project] = native["normalized_netlist_sha256"]
        balancing = {
            item["stage"]: item
            for item in events
            if item.get("stage", "").startswith("capacitor-balancing-fixture/")
        }
        assert set(balancing) == {
            "capacitor-balancing-fixture/control",
            "capacitor-balancing-fixture/fault",
        }
        for case, expected in (("control", "PASS"), ("fault", "FAIL")):
            row = balancing[f"capacitor-balancing-fixture/{case}"]
            assert row["sharing_status"] == expected
            assert (
                row["fixture_sha256"]
                == "a14055924b5a745b0505b803e52b17b0f1e6bf26cd7486131f3c911009e40ed2"
            )
            assert row["kicad_version"] == version
            assert row["image"] == expected_images[project]
        power = {
            item["stage"]: item
            for item in events
            if item.get("stage", "").startswith("capacitor-balance-power-fixture/")
        }
        assert set(power) == {
            "capacitor-balance-power-fixture/control",
            "capacitor-balance-power-fixture/fault",
        }
        for case, expected in (("control", "PASS"), ("fault", "FAIL")):
            row = power[f"capacitor-balance-power-fixture/{case}"]
            assert row["power_status"] == expected
            assert (
                row["fixture_sha256"]
                == balancing["capacitor-balancing-fixture/control"]["fixture_sha256"]
            )
            assert (
                row["normalized_netlist_sha256"]
                == balancing["capacitor-balancing-fixture/control"]["normalized_netlist_sha256"]
            )
            assert row["kicad_version"] == version
            assert row["image"] == expected_images[project]
        voltage = {
            item["stage"]: item
            for item in events
            if item.get("stage", "").startswith("capacitor-balance-voltage-fixture/")
        }
        assert set(voltage) == {
            "capacitor-balance-voltage-fixture/control",
            "capacitor-balance-voltage-fixture/fault",
        }
        for case, expected in (("control", "PASS"), ("fault", "FAIL")):
            row = voltage[f"capacitor-balance-voltage-fixture/{case}"]
            assert row["voltage_status"] == expected
            assert (
                row["fixture_sha256"]
                == balancing["capacitor-balancing-fixture/control"]["fixture_sha256"]
            )
            assert (
                row["normalized_netlist_sha256"]
                == balancing["capacitor-balancing-fixture/control"]["normalized_netlist_sha256"]
            )
            assert row["kicad_version"] == version
            assert row["image"] == expected_images[project]
        assert_capacitor_leakage_events(events, balancing, version, expected_images[project])
        assert_capacitor_short_events(events, balancing, version, expected_images[project])
        assert_capacitor_discharge_events(events, balancing, version, expected_images[project])
        assert_capacitor_initial_voltage_events(
            events, balancing, version, expected_images[project]
        )
        for case, expected in (
            ("constant-power-control", "PASS"),
            ("constant-power-fault", "FAIL"),
        ):
            row = results[f"component-voltage-rating-fixture/{case}"]
            assert row["constant_power_status"] == expected
            assert row["normalized_netlist_sha256"] == native["normalized_netlist_sha256"]
            assert row["kicad_version"] == version
            assert row["image"] == expected_images[project]
        for case, expected in (("hold-up-control", "PASS"), ("hold-up-fault", "FAIL")):
            row = results[f"component-voltage-rating-fixture/{case}"]
            assert row["hold_up_status"] == expected
            assert row["normalized_netlist_sha256"] == native["normalized_netlist_sha256"]
            assert row["kicad_version"] == version
            assert row["image"] == expected_images[project]
        for case, expected in (("charging-control", "PASS"), ("charging-fault", "FAIL")):
            row = results[f"component-voltage-rating-fixture/{case}"]
            assert row["charging_status"] == expected
            assert row["normalized_netlist_sha256"] == native["normalized_netlist_sha256"]
            assert row["kicad_version"] == version
            assert row["image"] == expected_images[project]
        for case, expected in (("transient-control", "PASS"), ("transient-fault", "FAIL")):
            row = results[f"component-voltage-rating-fixture/{case}"]
            assert row["transient_status"] == expected
            assert row["normalized_netlist_sha256"] == native["normalized_netlist_sha256"]
            assert row["kicad_version"] == version
            assert row["image"] == expected_images[project]
        for case, expected in (("ripple-loss-control", "PASS"), ("ripple-loss-fault", "FAIL")):
            row = results[f"component-voltage-rating-fixture/{case}"]
            assert row["ripple_loss_status"] == expected
            assert row["normalized_netlist_sha256"] == native["normalized_netlist_sha256"]
            assert row["kicad_version"] == version
        assert_ripple_spectrum_events(results, native, version)
        for case, expected in (("ripple-control", "PASS"), ("ripple-fault", "FAIL")):
            row = results[f"component-voltage-rating-fixture/{case}"]
            assert row["ripple_status"] == expected
            assert row["normalized_netlist_sha256"] == native["normalized_netlist_sha256"]
            assert row["kicad_version"] == version
        for case, expected in (("derated-control", "PASS"), ("derated-fault", "FAIL")):
            row = results[f"component-voltage-rating-fixture/{case}"]
            assert row["derated_status"] == expected
            assert row["normalized_netlist_sha256"] == native["normalized_netlist_sha256"]
            assert row["kicad_version"] == version
            assert row["image"] == expected_images[project]
        assert results["component-voltage-rating-fixture/control"]["utilization_status"] == "PASS"
        for case, expected in (("reverse-control", "PASS"), ("reverse-fault", "FAIL")):
            row = results[f"component-voltage-rating-fixture/{case}"]
            assert row["reverse_status"] == expected
            assert row["normalized_netlist_sha256"] == native["normalized_netlist_sha256"]
            assert row["fixture_sha256"] == expected_fixture_sha256
            assert row["kicad_version"] == version
            assert row["image"] == expected_images[project]
        assert (
            results["component-voltage-rating-fixture/over-limit-fault"]["utilization_status"]
            == "FAIL"
        )
        for case in (
            "component-voltage-rating-fixture/control",
            "component-voltage-rating-fixture/over-limit-fault",
        ):
            assert results[case]["kicad_version"] == version
            assert results[case]["image"] == expected_images[project]
            assert results[case]["fixture_sha256"] == expected_fixture_sha256
            assert results[case]["repeatable"] == "true"
            assert results[case]["normalized_erc_sha256"] == native["normalized_erc_sha256"]
            assert results[case]["native_erc_error_types"] == "none"
        power_results = {
            item["stage"]: item
            for item in events
            if item.get("stage", "").startswith("component-power-rating-fixture/")
        }
        assert set(power_results) == {
            "component-power-rating-fixture/native-export",
            "component-power-rating-fixture/control",
            "component-power-rating-fixture/over-limit-fault",
            "component-power-rating-fixture/thermal-control",
            "component-power-rating-fixture/thermal-fault",
            "component-power-rating-fixture/resistive-control",
            "component-power-rating-fixture/resistive-fault",
            "component-power-rating-fixture/pulse-control",
            "component-power-rating-fixture/pulse-fault",
            "component-power-rating-fixture/average-control",
            "component-power-rating-fixture/average-fault",
        }
        for case, expected in (("average-control", "PASS"), ("average-fault", "FAIL")):
            row = power_results[f"component-power-rating-fixture/{case}"]
            assert row["average_status"] == expected
            assert (
                row["normalized_netlist_sha256"]
                == power_results["component-power-rating-fixture/native-export"][
                    "normalized_netlist_sha256"
                ]
            )
            assert row["kicad_version"] == version
        for case, expected in (("pulse-control", "PASS"), ("pulse-fault", "FAIL")):
            row = power_results[f"component-power-rating-fixture/{case}"]
            assert row["pulse_duration_status"] == expected
            assert (
                row["normalized_netlist_sha256"]
                == power_results["component-power-rating-fixture/native-export"][
                    "normalized_netlist_sha256"
                ]
            )
            assert row["kicad_version"] == version
        for case, expected in (("resistive-control", "PASS"), ("resistive-fault", "FAIL")):
            row = power_results[f"component-power-rating-fixture/{case}"]
            assert row["resistive_status"] == expected
            assert (
                row["normalized_netlist_sha256"]
                == power_results["component-power-rating-fixture/native-export"][
                    "normalized_netlist_sha256"
                ]
            )
            assert row["kicad_version"] == version
        for case, expected in (("thermal-control", "PASS"), ("thermal-fault", "FAIL")):
            row = power_results[f"component-power-rating-fixture/{case}"]
            assert row["thermal_status"] == expected
            assert (
                row["normalized_netlist_sha256"]
                == power_results["component-power-rating-fixture/native-export"][
                    "normalized_netlist_sha256"
                ]
            )
            assert row["kicad_version"] == version
        power_native = power_results["component-power-rating-fixture/native-export"]
        assert power_native["status"] == "PASS"
        assert power_native["fixture_sha256"] == expected_power_fixture_sha256
        assert power_native["kicad_version"] == version
        assert power_native["image"] == expected_images[project]
        assert power_native["repeatable"] == "true"
        assert power_native["repeatability_basis"] == "normalized_netlist_and_erc_types"
        assert (
            power_native["normalized_netlist_sha256"]
            == power_native["repeat_normalized_netlist_sha256"]
        )
        assert power_native["normalized_erc_sha256"] == power_native["repeat_normalized_erc_sha256"]
        assert power_native["native_erc_error_types"] == "none"
        power_normalized_hashes[project] = power_native["normalized_netlist_sha256"]
        assert (
            power_results["component-power-rating-fixture/control"]["utilization_status"] == "PASS"
        )
        assert (
            power_results["component-power-rating-fixture/over-limit-fault"]["utilization_status"]
            == "FAIL"
        )
        for case in (
            "component-power-rating-fixture/control",
            "component-power-rating-fixture/over-limit-fault",
        ):
            assert power_results[case]["kicad_version"] == version
            assert power_results[case]["image"] == expected_images[project]
            assert power_results[case]["fixture_sha256"] == expected_power_fixture_sha256
            assert power_results[case]["repeatable"] == "true"
            assert (
                power_results[case]["normalized_erc_sha256"]
                == power_native["normalized_erc_sha256"]
            )
            assert power_results[case]["native_erc_error_types"] == "none"
        contact_results = {
            item["stage"]: item
            for item in events
            if item.get("stage", "").startswith("connector-contact-rating-fixture/")
        }
        assert set(contact_results) == {
            "connector-contact-rating-fixture/native-export",
            "connector-contact-rating-fixture/control",
            "connector-contact-rating-fixture/over-limit-fault",
            "connector-contact-rating-fixture/group-control",
            "connector-contact-rating-fixture/group-over-limit-fault",
        }
        contact_native = contact_results["connector-contact-rating-fixture/native-export"]
        assert contact_native["status"] == "PASS"
        assert contact_native["fixture_sha256"] == expected_contact_fixture_sha256
        assert contact_native["kicad_version"] == version
        assert contact_native["image"] == expected_images[project]
        assert contact_native["repeatable"] == "true"
        assert contact_native["repeatability_basis"] == "normalized_netlist_and_erc_types"
        assert (
            contact_native["normalized_netlist_sha256"]
            == contact_native["repeat_normalized_netlist_sha256"]
        )
        assert (
            contact_native["normalized_erc_sha256"]
            == contact_native["repeat_normalized_erc_sha256"]
        )
        assert contact_native["native_erc_error_types"] == "none"
        contact_normalized_hashes[project] = contact_native["normalized_netlist_sha256"]
        assert (
            contact_results["connector-contact-rating-fixture/control"]["utilization_status"]
            == "PASS"
        )
        assert (
            contact_results["connector-contact-rating-fixture/over-limit-fault"][
                "utilization_status"
            ]
            == "FAIL"
        )
        assert (
            contact_results["connector-contact-rating-fixture/group-control"]["utilization_status"]
            == "PASS"
        )
        assert_contact_voltage_events(contact_results)
        assert (
            contact_results["connector-contact-rating-fixture/group-over-limit-fault"][
                "utilization_status"
            ]
            == "FAIL"
        )
        for case in (
            "connector-contact-rating-fixture/control",
            "connector-contact-rating-fixture/over-limit-fault",
            "connector-contact-rating-fixture/group-control",
            "connector-contact-rating-fixture/group-over-limit-fault",
        ):
            assert contact_results[case]["kicad_version"] == version
            assert contact_results[case]["image"] == expected_images[project]
            assert contact_results[case]["fixture_sha256"] == expected_contact_fixture_sha256
            assert contact_results[case]["repeatable"] == "true"
            assert (
                contact_results[case]["normalized_erc_sha256"]
                == contact_native["normalized_erc_sha256"]
            )
            assert contact_results[case]["native_erc_error_types"] == "none"
        mosfet_results = {
            item["stage"]: item
            for item in events
            if item.get("stage", "").startswith("component-mosfet-stress-fixture/")
        }
        assert set(mosfet_results) == {
            "component-mosfet-stress-fixture/native-export",
            "component-mosfet-stress-fixture/control",
            "component-mosfet-stress-fixture/over-limit-fault",
        }
        mosfet_native = mosfet_results["component-mosfet-stress-fixture/native-export"]
        assert mosfet_native["status"] == "PASS"
        assert mosfet_native["fixture_sha256"] == expected_mosfet_fixture_sha256
        assert mosfet_native["kicad_version"] == version
        assert mosfet_native["image"] == expected_images[project]
        assert mosfet_native["repeatable"] == "true"
        assert mosfet_native["repeatability_basis"] == "normalized_netlist_and_erc_types"
        assert (
            mosfet_native["normalized_netlist_sha256"]
            == mosfet_native["repeat_normalized_netlist_sha256"]
        )
        assert (
            mosfet_native["normalized_erc_sha256"] == mosfet_native["repeat_normalized_erc_sha256"]
        )
        assert mosfet_native["native_erc_error_types"] == "none"
        mosfet_normalized_hashes[project] = mosfet_native["normalized_netlist_sha256"]
        assert (
            mosfet_results["component-mosfet-stress-fixture/control"]["utilization_status"]
            == "PASS"
        )
        assert (
            mosfet_results["component-mosfet-stress-fixture/over-limit-fault"]["utilization_status"]
            == "FAIL"
        )
        for case in (
            "component-mosfet-stress-fixture/control",
            "component-mosfet-stress-fixture/over-limit-fault",
        ):
            assert mosfet_results[case]["kicad_version"] == version
            assert mosfet_results[case]["image"] == expected_images[project]
            assert mosfet_results[case]["fixture_sha256"] == expected_mosfet_fixture_sha256
            assert mosfet_results[case]["repeatable"] == "true"
            assert mosfet_results[case]["native_erc_error_types"] == "none"
        receipt = root / native["command_receipt"]
        assert receipt.is_file()
        command = json.loads(receipt.read_text())
        mounts = tuple(
            command["argv"][index + 1]
            for (index, item) in enumerate(command["argv"][:-1])
            if item == "-v"
        )
        assert len(mounts) == 3
        assert sum(item.endswith(":/fixtures:ro") for item in mounts) == 1
        assert sum(item.endswith(":/mosfet-fixture:ro") for item in mounts) == 1
        assert sum(item.endswith(":/output:rw") for item in mounts) == 1
    assert len(set(normalized_hashes.values())) == 1
    assert len(set(power_normalized_hashes.values())) == 1
    assert len(set(contact_normalized_hashes.values())) == 1
    assert len(set(mosfet_normalized_hashes.values())) == 1
