"""Assert native frequency-band ripple evidence against the export."""

from typing import Any


def assert_ripple_spectrum_events(
    results: dict[str, dict[str, Any]], native: dict[str, Any], version: str
) -> None:
    for case, expected in (("control", "PASS"), ("fault", "FAIL")):
        row = results[f"component-voltage-rating-fixture/ripple-spectrum-{case}"]
        assert row["spectrum_status"] == expected
        assert row["spectrum_current_status"] == expected
        assert row["normalized_netlist_sha256"] == native["normalized_netlist_sha256"]
        assert row["kicad_version"] == version
