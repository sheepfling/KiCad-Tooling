"""Native relay contact bypass fault and control."""

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.component_relay_contacts import relay_contact_joins
from kicad_tooling.validate import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

ROOT = Path(__file__).parent / "fixtures/design_lint/relay-contacts-native"
HASHES = {
    "fault": "b77f8f049363b66fc26f0866d231dfa3757c10336e9ec839fa6c95a770ef8096",
    "control": "dca976e49c8be8043c2691286b407da43c911885c9c7a72a5cc228ba7763fb40",
}
RULE_ID = "component.relay_contact_bypassed"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_relay_contacts_native_sources_are_pinned():
    for case, expected in HASHES.items():
        assert hashlib.sha256((ROOT / f"{case}.kicad_sch").read_bytes()).hexdigest() == expected


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_RELAY_CONTACTS_FIXTURES") != "1",
    reason="native power fixtures run in package acceptance",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_relay_contacts_fault_and_control(tmp_path: Path, version: str):
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    command = execute_kicad_cli(
        image,
        ("kicad-cli", "version"),
        tmp_path,
        home_directory=f"relay_contacts-version-{version}",
    )
    assert command.returncode == 0
    assert command.stdout.strip() == version
    results = {}
    for case, expected in HASHES.items():
        content = (ROOT / f"{case}.kicad_sch").read_bytes()
        assert hashlib.sha256(content).hexdigest() == expected
        source = tmp_path / f"{case}.kicad_sch"
        source.write_bytes(content)
        exports = []
        for run in ("first", "repeat"):
            output = tmp_path / f"{case}-{run}.xml"
            command = execute_kicad_cli(
                image,
                (
                    "kicad-cli",
                    "sch",
                    "export",
                    "netlist",
                    "--format",
                    "kicadxml",
                    "--output",
                    str(output),
                    str(source),
                ),
                tmp_path,
                home_directory=f"relay_contacts-{version}-{case}-{run}",
            )
            assert command.returncode == 0, command.model_dump_json(indent=2)
            exports.append(read_netlist(output))
        assert exports[0] == exports[1]
        assert exports[0].component_symbols["K1"] == "Relay:Relay_SPDT"
        results[case] = relay_contact_joins(exports[0])
    assert len(results["fault"]) == 1
    assert results["fault"][0].common_pin == "K1.11"
    assert results["fault"][0].switched_pins == ("K1.14",)
    assert results["control"] == ()
