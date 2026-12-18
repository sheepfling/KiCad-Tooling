"""Verify allowed and forbidden net assignments on pinned KiCad exports."""

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.electrical import grounding_checks, pin_relationship_checks
from kicad_tooling.hwrepo.grounding_models import GroundDomain, GroundingAnalysis
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.evidence_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
        reason="Requires pinned native KiCad images",
    ),
]

FIXTURES = (
    Path(__file__).parent
    / "fixtures/design_lint/connector-footprint-named-return-divergence-native"
)
HASHES = {
    "three-peer-control": "5115a6e1a0d4d50e162dbd67fff989918a893c7763f48a83866f346c8b74a7cf",
    "three-peer-fault": "e660e07659ff2403110e1ee10bf1b2380b63a266a2cdc2c6cef876f51f4cfc9e",
}


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_allowed_and_forbidden_rails(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    result = execute_kicad_cli(image, ("kicad-cli", "version"), tmp_path, home_directory="version")
    assert result.returncode == 0 and result.stdout.strip() == version
    spec = PinConnectivityAnalysis(
        basis="Synthetic approved return assignments",
        rules=(
            PinRelationshipRule(
                id="returns",
                basis="Synthetic common return",
                topology="assigned",
                pins=("J1.1", "J2.1", "J3.1"),
                require_complete_symbol_inventory=True,
                allowed_nets=("GND",),
                forbidden_nets=("COMMON_ANCHOR",),
            ),
        ),
    )
    for case, digest in HASHES.items():
        source = (FIXTURES / f"{case}.kicad_sch").read_bytes()
        assert hashlib.sha256(source).hexdigest() == digest
        schematic = tmp_path / f"{case}.kicad_sch"
        schematic.write_bytes(source)
        exports: list[NetlistContract] = []
        for run in ("first", "repeat"):
            output = tmp_path / f"{case}-{run}.xml"
            result = execute_kicad_cli(
                image,
                (
                    "kicad-cli",
                    "sch",
                    "export",
                    "netlist",
                    "--format",
                    "kicadxml",
                    "-o",
                    str(output),
                    str(schematic),
                ),
                tmp_path,
                home_directory=f"{case}-{run}",
            )
            assert result.returncode == 0, result.stderr
            exports.append(read_netlist(output))
        assert exports[0] == exports[1]
        assert {"J1", "J2", "J3"} <= set(exports[0].complete_symbol_inventories)
        common = PinConnectivityAnalysis(
            basis="Synthetic approved shared return",
            rules=(
                PinRelationshipRule(
                    id="common",
                    basis="Synthetic shared rail",
                    topology="common_net",
                    pins=("J1.1", "J2.1", "J3.1"),
                    allowed_nets=("GND",),
                    forbidden_nets=("COMMON_ANCHOR",),
                ),
            ),
        )
        (common_check,) = pin_relationship_checks(common, exports[0])
        assert common_check.status == ("PASS" if case.endswith("control") else "FAIL")
        incomplete = exports[0].model_copy(update={"complete_symbol_inventories": ()})
        ground = GroundingAnalysis(
            basis="Synthetic",
            domains=(GroundDomain(net="GND", pins=("J1.1", "J2.1", "J3.1")),),
            require_complete_symbol_inventory=True,
        )
        assert grounding_checks(ground, exports[0])[0].status == (
            "PASS" if case.endswith("control") else "FAIL"
        )
        assert grounding_checks(ground, incomplete)[0].status == "FAIL"
        (incomplete_check,) = pin_relationship_checks(common, incomplete)
        assert incomplete_check.status == "FAIL"
        assert "incomplete native symbol inventories" in incomplete_check.detail
        peer_spec = PinConnectivityAnalysis(
            basis="Synthetic external peer requirement",
            rules=(
                PinRelationshipRule(
                    id="peer",
                    basis="Synthetic shared return peers",
                    topology="assigned",
                    pins=("J3.1",),
                    minimum_peer_components=2,
                    peer_references=("J1", "J2"),
                    require_complete_peer_inventories=True,
                ),
            ),
        )
        required = PinConnectivityAnalysis(
            basis="Synthetic required external pins",
            rules=(
                PinRelationshipRule(
                    id="required",
                    basis="Synthetic shared return",
                    topology="common_net",
                    pins=("J1.1", "J2.1"),
                    required_peer_pins=("J3.1",),
                ),
            ),
        )
        (required_check,) = pin_relationship_checks(required, exports[0])
        assert required_check.status == ("PASS" if case.endswith("control") else "FAIL")
        isolation = PinConnectivityAnalysis(
            basis="Synthetic reviewed isolation",
            rules=(
                PinRelationshipRule(
                    id="isolation",
                    basis="Synthetic distinct return",
                    topology="assigned",
                    pins=("J1.1",),
                    forbidden_peer_pins=("J3.2",),
                ),
            ),
        )
        (isolation_check,) = pin_relationship_checks(isolation, exports[0])
        assert isolation_check.status == "PASS", isolation_check.detail
        shorted = isolation.model_copy(
            update={
                "rules": (isolation.rules[0].model_copy(update={"forbidden_peer_pins": ("J2.1",)}),)
            }
        )
        (short_check,) = pin_relationship_checks(shorted, exports[0])
        assert short_check.status == ("FAIL" if case.endswith("control") else "PASS"), (
            short_check.detail
        )
        (peer_check,) = pin_relationship_checks(peer_spec, exports[0])
        fanout = PinConnectivityAnalysis(
            basis="Synthetic reviewed fanout",
            rules=(
                PinRelationshipRule(
                    id="fanout",
                    basis="Synthetic maximum external references",
                    topology="assigned",
                    pins=("J1.1",),
                    maximum_external_references=1,
                ),
            ),
        )
        (fanout_check,) = pin_relationship_checks(fanout, exports[0])
        assert fanout_check.status == ("FAIL" if case.endswith("control") else "PASS"), (
            fanout_check.detail
        )
        pin_fanout = fanout.model_copy(
            update={
                "rules": (
                    fanout.rules[0].model_copy(
                        update={"maximum_external_references": None, "maximum_external_pins": 1}
                    ),
                )
            }
        )
        (pin_fanout_check,) = pin_relationship_checks(pin_fanout, exports[0])
        assert pin_fanout_check.status == ("FAIL" if case.endswith("control") else "PASS"), (
            pin_fanout_check.detail
        )
        allowlist = fanout.model_copy(
            update={
                "rules": (
                    fanout.rules[0].model_copy(
                        update={"maximum_external_references": None, "allowed_peer_pins": ("J2.1",)}
                    ),
                )
            }
        )
        (allowlist_check,) = pin_relationship_checks(allowlist, exports[0])
        assert allowlist_check.status == ("FAIL" if case.endswith("control") else "PASS"), (
            allowlist_check.detail
        )
        minimum = fanout.model_copy(
            update={
                "rules": (
                    fanout.rules[0].model_copy(
                        update={"maximum_external_references": None, "minimum_external_pins": 2}
                    ),
                )
            }
        )
        (minimum_check,) = pin_relationship_checks(minimum, exports[0])
        assert minimum_check.status == ("PASS" if case.endswith("control") else "FAIL"), (
            minimum_check.detail
        )
        exact = PinConnectivityAnalysis(
            basis="Synthetic exact membership",
            rules=(
                PinRelationshipRule(
                    id="exact",
                    basis="Reviewed net members",
                    topology="common_net",
                    pins=("J1.1", "J2.1"),
                    exact_net_members=("J1.1", "J2.1", "J3.1"),
                ),
            ),
        )
        (exact_check,) = pin_relationship_checks(exact, exports[0])
        assert exact_check.status == ("PASS" if case.endswith("control") else "FAIL"), (
            exact_check.detail
        )
        diversity = fanout.model_copy(
            update={
                "rules": (
                    fanout.rules[0].model_copy(
                        update={
                            "pins": ("J1.1", "J2.1", "J3.1"),
                            "maximum_external_references": None,
                            "minimum_distinct_nets": 1,
                            "maximum_distinct_nets": 2,
                        }
                    ),
                )
            }
        )
        (diversity_check,) = pin_relationship_checks(diversity, exports[0])
        assert diversity_check.status == ("PASS" if case.endswith("control") else "FAIL"), (
            diversity_check.detail
        )
        diversity = diversity.model_copy(
            update={
                "rules": (
                    diversity.rules[0].model_copy(
                        update={"minimum_distinct_nets": 2, "maximum_distinct_nets": 3}
                    ),
                )
            }
        )
        (diversity_check,) = pin_relationship_checks(diversity, exports[0])
        assert diversity_check.status == ("FAIL" if case.endswith("control") else "PASS"), (
            diversity_check.detail
        )
        inventory = PinConnectivityAnalysis(
            basis="Synthetic full pin review",
            reviewed_pin_inventories={"J1": ("1", "2")},
            rules=(
                PinRelationshipRule(
                    id="first", basis="Synthetic", topology="assigned", pins=("J1.1",)
                ),
                PinRelationshipRule(
                    id="second", basis="Synthetic", topology="assigned", pins=("J1.2",)
                ),
            ),
        )
        inventory_checks = pin_relationship_checks(inventory, exports[0])
        assert inventory_checks[0].id == "pin-connectivity/inventory/J1"
        assert inventory_checks[0].status == "PASS", inventory_checks[0].detail
        functions = PinConnectivityAnalysis(
            basis="Synthetic pin identity",
            rules=(
                PinRelationshipRule(
                    id="functions",
                    basis="Reviewed symbol functions",
                    topology="assigned",
                    pins=("J1.1", "J1.2"),
                    expected_pin_functions={"J1.1": "GND", "J1.2": "AUX_REF"},
                    expected_pin_electrical_types={"J1.1": "passive", "J1.2": "passive"},
                    expected_component_symbols={"J1": "Lint:NamedPeerPowerInputA"},
                    expected_component_footprints={"J1": "Synthetic:Package"},
                ),
            ),
        )
        (function_check,) = pin_relationship_checks(functions, exports[0])
        assert function_check.status == "PASS", function_check.detail
        swapped = functions.model_copy(
            update={
                "rules": (
                    functions.rules[0].model_copy(
                        update={"expected_pin_functions": {"J1.1": "AUX_REF"}}
                    ),
                )
            }
        )
        (swapped_check,) = pin_relationship_checks(swapped, exports[0])
        assert swapped_check.status == "FAIL", swapped_check.detail
        assert peer_check.status == ("PASS" if case.endswith("control") else "FAIL")
        (check,) = pin_relationship_checks(spec, exports[0])
        assert check.status == ("PASS" if case.endswith("control") else "FAIL")
