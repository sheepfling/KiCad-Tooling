"""Assert charge bypass native evidence for each pinned version."""

from typing import Any


def assert_charge_bypass_events(
    events: tuple[dict[str, Any], ...], version: str, image: str
) -> None:
    results = {
        event["stage"]: event
        for event in events
        if event["stage"].startswith("capacitor-charge-bypass-fixture/")
    }
    assert len(results) == 3
    for case, bypass, duration in (
        ("control", "PASS", "PASS"),
        ("fault", "FAIL", "NOT_APPLICABLE"),
    ):
        row = results[f"capacitor-charge-bypass-fixture/{case}"]
        assert row["status"] == "PASS"
        assert row["bypass_status"] == bypass
        assert row["charge_time_status"] == duration
        assert row["kicad_version"] == version
        assert row["image"] == image
    assert (
        results["capacitor-charge-bypass-fixture/control"]["normalized_netlist_sha256"]
        == results["capacitor-charge-bypass-fixture/fault"]["normalized_netlist_sha256"]
    )
    row = results["capacitor-charge-bypass-fixture/open"]
    assert row["status"] == "PASS"
    assert row["bypass_status"] == "NOT_RUN"
    assert row["charge_time_status"] == "NOT_APPLICABLE"
    assert row["kicad_version"] == version
    assert row["image"] == image
    assert (
        row["fixture_sha256"] == "9fec3c53b7234595df2af19e4c962c3ea4f20b1a2fbe266bd1bcffa3b4a0d5e6"
    )


def assert_discharge_bypass_events(
    events: tuple[dict[str, Any], ...], version: str, image: str
) -> None:
    results = {
        event["stage"]: event
        for event in events
        if event["stage"].startswith("capacitor-discharge-bypass-fixture/")
    }
    assert len(results) == 2
    hashes = set()
    for case, bypass, duration in (
        ("control", "PASS", "PASS"),
        ("fault", "FAIL", "NOT_APPLICABLE"),
    ):
        row = results[f"capacitor-discharge-bypass-fixture/{case}"]
        assert row["status"] == "PASS"
        assert row["bypass_status"] == bypass
        assert row["discharge_time_status"] == duration
        assert row["kicad_version"] == version
        assert row["image"] == image
        hashes.add(row["normalized_netlist_sha256"])
    assert len(hashes) == 1


def assert_capacitor_bypass_events(
    events: tuple[dict[str, Any], ...], version: str, image: str
) -> None:
    assert_charge_bypass_events(events, version, image)
    assert_discharge_bypass_events(events, version, image)
