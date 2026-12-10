"""USB reports for deterministic synthetic hash-seed verification."""

from __future__ import annotations

import hashlib

from pydantic import TypeAdapter

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.design_lint_fixtures import coach
from tests.json_types import JsonObject
from tests.usb_data_path_support import (
    usb_bonded_reference_map,
    usb_bonded_reference_netlist,
    usb_data_map,
    usb_netlist,
)
from tests.usb_peer_reference_support import usb_multiport_peer_netlist
from tests.usb_peer_superspeed_support import superspeed_peer_netlist


def _bonded_reference_lint_report(*, fault: bool) -> JsonObject:
    """Serialize a mapped USB reference bond fault or exact control."""
    observed = usb_bonded_reference_netlist(fault="wrong-net" if fault else None)
    netlist_sha256 = hashlib.sha256(observed.model_dump_json().encode("utf-8")).hexdigest()
    report = evaluate(
        "synthetic-usb-bonded-reference-fault"
        if fault
        else "synthetic-usb-bonded-reference-control",
        coach(observed, netlist_sha256),
        DesignLintPolicy(usb_data_path_map=usb_bonded_reference_map()),
    )
    return report.model_dump(mode="json")


def _data_path_lint_report(*, topology: str, fault: str | None = None) -> JsonObject:
    """Serialize a project-mapped USB data path with source-bound evidence."""
    observed = usb_netlist(topology, fault=fault)
    netlist_sha256 = hashlib.sha256(observed.model_dump_json().encode("utf-8")).hexdigest()
    report = evaluate(
        f"synthetic-usb-data-path-{topology}-{fault or 'control'}",
        coach(observed, netlist_sha256),
        DesignLintPolicy(usb_data_path_map=usb_data_map(topology)),
    )
    return report.model_dump(mode="json")


def report_cases() -> JsonObject:
    """Build USB fault/control reports used by the hash-seed probe."""
    return TypeAdapter(JsonObject).validate_python(
        {
            "usb_data_path_series_fault": _data_path_lint_report(
                topology="series_resistor", fault="missing-dp-resistor"
            ),
            "usb_data_path_series_control": _data_path_lint_report(topology="series_resistor"),
            "usb_data_path_direct_topology_control": _data_path_lint_report(topology="direct"),
            "usb_reference_bond_fault": _bonded_reference_lint_report(fault=True),
            "usb_reference_bond_control": _bonded_reference_lint_report(fault=False),
            "usb_multiport_peer_fault": evaluate(
                "synthetic-usb-multiport-peer-reference-fault",
                coach(usb_multiport_peer_netlist(connector_count=3)),
                DesignLintPolicy(),
            ).model_dump(mode="json"),
            "usb_multiport_peer_control": evaluate(
                "synthetic-usb-multiport-peer-reference-control",
                coach(usb_multiport_peer_netlist(common_references=True, connector_count=3)),
                DesignLintPolicy(),
            ).model_dump(mode="json"),
            "usb_superspeed_peer_fault": evaluate(
                "synthetic-usb-superspeed-peer-reference-fault",
                coach(superspeed_peer_netlist()),
                DesignLintPolicy(),
            ).model_dump(mode="json"),
            "usb_superspeed_peer_control": evaluate(
                "synthetic-usb-superspeed-peer-reference-control",
                coach(
                    superspeed_peer_netlist(
                        connector_reference_net="BOARD_GND",
                        phy_reference_net="BOARD_GND",
                    )
                ),
                DesignLintPolicy(),
            ).model_dump(mode="json"),
        }
    )
