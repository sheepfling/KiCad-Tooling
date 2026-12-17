"""Assertions for the pinned native fuse-rating fixture."""

import hashlib
from pathlib import Path
from typing import Any


def assert_fuse_rating_events(
    events: tuple[dict[str, Any], ...], repository: Path, version: str, image: str
) -> None:
    fixture = (
        repository
        / "tests/fixtures/design_lint/component-voltage-ratings/fuse-rating-control.kicad_sch"
    )
    expected_hash = hashlib.sha256(fixture.read_bytes()).hexdigest()
    rows = {
        event["stage"]: event
        for event in events
        if event.get("stage", "").startswith("fuse-rating-fixture/")
    }
    assert set(rows) == {
        "fuse-rating-fixture/native-export",
        "fuse-rating-fixture/control",
        "fuse-rating-fixture/fault",
    }
    for case, expected in (("control", "PASS"), ("fault", "FAIL")):
        row = rows[f"fuse-rating-fixture/{case}"]
        assert row["status"] == "PASS"
        assert row["interrupting_status"] == expected
        assert row["fixture_sha256"] == expected_hash
        assert row["kicad_version"] == version
        assert row["image"] == image

    coordination = {
        event["stage"]: event
        for event in events
        if event.get("stage", "").startswith("fuse-coordination-fixture/")
    }
    assert set(coordination) == {
        "fuse-coordination-fixture/control",
        "fuse-coordination-fixture/fault",
    }
    for case, expected in (("control", "PASS"), ("fault", "FAIL")):
        row = coordination[f"fuse-coordination-fixture/{case}"]
        assert row["status"] == "PASS"
        assert row["fixture_sha256"] == expected_hash
        assert row["kicad_version"] == version
        assert row["image"] == image
        assert row["results"] == ",".join(
            f"{name}={expected}"
            for name in ("fuse-clearing-time", "fuse-clearing-withstand", "fuse-startup-pre-arcing")
        )

    bypass_fixture = fixture.with_name("fuse-bypass.kicad_sch")
    bypass_hash = hashlib.sha256(bypass_fixture.read_bytes()).hexdigest()
    bypass = {
        event["stage"]: event
        for event in events
        if event.get("stage", "").startswith("fuse-bypass-fixture/")
    }
    assert set(bypass) == {"fuse-bypass-fixture/control", "fuse-bypass-fixture/fault"}
    for case, expected in (("control", "PASS"), ("fault", "FAIL")):
        row = bypass[f"fuse-bypass-fixture/{case}"]
        assert row["status"] == "PASS"
        assert row["bypass_status"] == expected
        assert row["fixture_sha256"] == bypass_hash
        assert row["kicad_version"] == version
        assert row["image"] == image
    assert (
        bypass["fuse-bypass-fixture/control"]["netlist_sha256"]
        == (bypass["fuse-bypass-fixture/fault"]["netlist_sha256"])
    )

    membership = {
        event["stage"]: event
        for event in events
        if event.get("stage", "").startswith("power-connectivity-fixture/")
    }
    assert set(membership) == {
        "power-connectivity-fixture/control",
        "power-connectivity-fixture/fault",
    }
    for case, expected in (("control", "PASS"), ("fault", "FAIL")):
        row = membership[f"power-connectivity-fixture/{case}"]
        assert row["status"] == "PASS"
        assert row["membership_status"] == expected
        assert row["fixture_sha256"] == bypass_hash
        assert row["kicad_version"] == version
        assert row["image"] == image
        assert row["netlist_sha256"] == bypass["fuse-bypass-fixture/control"]["netlist_sha256"]
