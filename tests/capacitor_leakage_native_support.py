"""Assertions for source-bound native capacitor leakage screens."""


def assert_capacitor_leakage_events(events, balancing, version, image):
    leakage = {
        item["stage"]: item
        for item in events
        if item.get("stage", "").startswith("capacitor-leakage-screen-fixture/")
    }
    assert set(leakage) == {
        "capacitor-leakage-screen-fixture/control",
        "capacitor-leakage-screen-fixture/fault",
    }
    for case, expected in (("control", "PASS"), ("fault", "FAIL")):
        row = leakage[f"capacitor-leakage-screen-fixture/{case}"]
        assert row["leakage_status"] == expected
        assert row["adjusted_status"] == ("FAIL" if expected == "PASS" else "NOT_APPLICABLE")
        assert row["power_status"] == ("PASS" if expected == "PASS" else "NOT_APPLICABLE")
        assert row["resistor_voltage_status"] == (
            "PASS" if expected == "PASS" else "NOT_APPLICABLE"
        )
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
