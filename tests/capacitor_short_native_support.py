"""Assertions for source-bound native capacitor short-fault controls."""


def assert_capacitor_short_events(events, balancing, version, image):
    rows = {
        item["stage"]: item
        for item in events
        if item.get("stage", "").startswith("capacitor-single-short-fixture/")
    }
    assert set(rows) == {
        "capacitor-single-short-fixture/control",
        "capacitor-single-short-fixture/fault",
    }
    for case, expected in (("control", "PASS"), ("fault", "FAIL")):
        row = rows[f"capacitor-single-short-fixture/{case}"]
        assert row["short_status"] == expected
        assert row["resistor_voltage_status"] == "PASS"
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
        assert row["image"] == image


def assert_capacitor_initial_voltage_events(events, balancing, version, image):
    rows = {
        item["stage"]: item
        for item in events
        if item.get("stage", "").startswith("capacitor-initial-voltage-fixture/")
    }
    assert set(rows) == {
        "capacitor-initial-voltage-fixture/control",
        "capacitor-initial-voltage-fixture/fault",
    }
    for case, expected in (("control", "PASS"), ("fault", "FAIL")):
        row = rows[f"capacitor-initial-voltage-fixture/{case}"]
        assert row["bound_status"] == expected
        assert (
            row["fixture_sha256"]
            == balancing["capacitor-balancing-fixture/control"]["fixture_sha256"]
        )
        assert (
            row["normalized_netlist_sha256"]
            == balancing["capacitor-balancing-fixture/control"]["normalized_netlist_sha256"]
        )
        assert row["kicad_version"] == version
        assert row["image"] == image


def assert_capacitor_discharge_events(events, balancing, version, image):
    rows = {
        item["stage"]: item
        for item in events
        if item.get("stage", "").startswith("capacitor-discharge-fixture/")
    }
    assert set(rows) == {"capacitor-discharge-fixture/control", "capacitor-discharge-fixture/fault"}
    for case, expected in (("control", "PASS"), ("fault", "FAIL")):
        row = rows[f"capacitor-discharge-fixture/{case}"]
        assert row["bound_status"] == expected
        assert (
            row["fixture_sha256"]
            == balancing["capacitor-balancing-fixture/control"]["fixture_sha256"]
        )
        assert (
            row["normalized_netlist_sha256"]
            == balancing["capacitor-balancing-fixture/control"]["normalized_netlist_sha256"]
        )
        assert row["kicad_version"] == version
        assert row["image"] == image
