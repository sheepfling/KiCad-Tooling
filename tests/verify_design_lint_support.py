"""Synthetic native evidence for verification design-lint gate tests."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

from kicad_tooling.check_all import check_all
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.discovery import load_config
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import (
    CheckAllSummary,
    CheckEvidence,
    CommandEvidence,
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
    ProjectTestContract,
    ValidationSummary,
)
from kicad_tooling.hwrepo.native_project_check_models import NativeProjectCheckRequest
from kicad_tooling.hwrepo.native_project_validation_models import NativeProjectValidationRequest
from kicad_tooling.validate import hashes
from kicad_tooling.verify import verify
from tests.verify_cross_interface_vbus_netlist import cross_interface_vbus_netlist_xml
from tests.verify_support import create_reference_project, native_summary, runner_environment


def _synthetic_netlist_xml(scenario: str) -> bytes:
    """Serialize a small deterministic connector netlist for gate regressions."""
    if scenario in {"three-interface-vbus-split-fault", "three-interface-vbus-common-control"}:
        return cross_interface_vbus_netlist_xml(scenario)

    export = ET.Element("export")
    components = ET.SubElement(export, "components")
    libparts = ET.SubElement(export, "libparts")
    pin_types: dict[str, str] = {}
    part_definitions: dict[str, tuple[tuple[str, str], ...]] = {}
    part_by_reference: dict[str, str] = {}
    part_libraries: dict[str, str] = {}
    component_footprints: dict[str, str] = {}

    if scenario == "two-port-split-ground":
        references = ("J1", "J2")
        pin_functions = (("7", "GND"), ("1", "PWR"))
        net_members = (
            ("GND1", (("J1", "7"),)),
            ("GND2", (("J2", "7"),)),
            ("+5V", (("J1", "1"),)),
        )
    elif scenario in {
        "two-peer-open-generic-contact-fault",
        "two-peer-common-generic-contact-control",
    }:
        references = ("J1", "J2")
        pin_functions = (("1", "Pin_1"), ("2", "GND"))
        if scenario == "two-peer-open-generic-contact-fault":
            contact_members = (("+5V", (("J1", "1"),)),)
        else:
            contact_members = (("+5V", (("J1", "1"), ("J2", "1"))),)
        net_members = (
            *contact_members,
            ("GND", (("J1", "2"), ("J2", "2"))),
        )
    elif scenario in {"four-port-db9-pwm-fault", "four-port-db9-pwm-control"}:
        references = tuple(f"J{index}" for index in range(1, 5))
        pin_functions = (("7", "GND"), ("9", "GND"))
        if scenario == "four-port-db9-pwm-fault":
            net_members = tuple(
                (
                    f"0V PWM {index}",
                    tuple((f"J{index}", pin) for pin in ("7", "9")),
                )
                for index in range(1, 5)
            )
        else:
            net_members = (
                (
                    "0V PWM",
                    tuple((f"J{index}", pin) for index in range(1, 5) for pin in ("7", "9")),
                ),
            )
    elif scenario in {
        "four-port-db9-peer-return-fault",
        "four-port-db9-peer-return-control",
    }:
        references = tuple(f"J{index}" for index in range(1, 5))
        pin_functions = (("7", "Pin_7"), ("9", "Pin_9"))
        if scenario == "four-port-db9-peer-return-fault":
            peer_nets = ("PORT_NORTH", "PORT_SOUTH", "PORT_EAST", "PORT_WEST")
            net_members = tuple(
                (net, tuple((reference, pin) for pin in ("7", "9")))
                for reference, net in zip(references, peer_nets, strict=True)
            )
        else:
            net_members = (
                (
                    "COMMON_PEER_RETURN",
                    tuple((reference, pin) for reference in references for pin in ("7", "9")),
                ),
            )
    elif scenario in {
        "footprint-alias-unanchored-open-fault",
        "footprint-alias-unanchored-open-control",
    }:
        references = ("J1", "J2")
        part_definitions = {
            "Peer_A": (("1", "Pin_1"), ("2", "Pin_2")),
            "Peer_B": (("1", "Pin_1"), ("2", "Pin_2")),
        }
        part_by_reference = {"J1": "Peer_A", "J2": "Peer_B"}
        part_libraries = {"Peer_A": "Connector_Generic", "Peer_B": "Connector_Generic"}
        component_footprints = {"J1": "Synthetic:Peer", "J2": "Synthetic:Peer"}
        if scenario == "footprint-alias-unanchored-open-fault":
            net_members = (
                ("PORT_A", (("J1", "1"),)),
                ("PORT_B", (("J2", "1"),)),
                ("DATA", (("J1", "2"),)),
            )
        else:
            net_members = (
                ("COMMON_ANCHOR", (("J1", "1"), ("J2", "1"))),
                ("DATA", (("J1", "2"), ("J2", "2"))),
            )
    elif scenario in {
        "footprint-alias-unanchored-all-open-fault",
        "footprint-alias-unanchored-all-open-control",
    }:
        references = ("J1", "J2")
        part_definitions = {
            "Peer_A": (("1", "Pin_1"), ("2", "Pin_2")),
            "Peer_B": (("1", "Pin_1"), ("2", "Pin_2")),
        }
        part_by_reference = {"J1": "Peer_A", "J2": "Peer_B"}
        part_libraries = {"Peer_A": "Connector_Generic", "Peer_B": "Connector_Generic"}
        component_footprints = {"J1": "Synthetic:Peer", "J2": "Synthetic:Peer"}
        if scenario == "footprint-alias-unanchored-all-open-fault":
            net_members = (("PORT_A", (("J1", "1"),)), ("PORT_B", (("J2", "1"),)))
        else:
            net_members = (
                ("PORT_A", (("J1", "1"),)),
                ("PORT_B", (("J2", "1"),)),
                ("DATA", (("J1", "2"), ("J2", "2"))),
            )
    elif scenario in {
        "two-usb-one-serial-split-return-fault",
        "two-usb-one-serial-reassigned-split-return-fault",
        "two-usb-one-serial-common-return-control",
    }:
        references = ("J1", "J2", "J3")
        part_definitions = {
            "USB_Port": (("1", "D+"), ("2", "D-"), ("3", "GND")),
            "Serial_Port": (("1", "TX"), ("2", "RX"), ("3", "Pin_3")),
        }
        part_by_reference = {"J1": "USB_Port", "J2": "Serial_Port", "J3": "USB_Port"}
        signal_members = (
            ("USB1_D+", (("J1", "1"),)),
            ("USB1_D-", (("J1", "2"),)),
            ("SERIAL_TX", (("J2", "1"),)),
            ("SERIAL_RX", (("J2", "2"),)),
            ("USB2_D+", (("J3", "1"),)),
            ("USB2_D-", (("J3", "2"),)),
        )
        if scenario == "two-usb-one-serial-split-return-fault":
            net_members = (
                *signal_members[:4],
                ("COMMON_RETURN", (("J1", "3"), ("J2", "3"))),
                *signal_members[4:],
                ("USB2_RETURN", (("J3", "3"),)),
            )
        elif scenario == "two-usb-one-serial-reassigned-split-return-fault":
            net_members = (
                *signal_members[:4],
                ("COMMON_RETURN", (("J1", "3"), ("J3", "3"))),
                ("SERIAL_RETURN", (("J2", "3"),)),
                *signal_members[4:],
            )
        else:
            net_members = (
                *signal_members[:4],
                ("COMMON_RETURN", (("J1", "3"), ("J2", "3"), ("J3", "3"))),
                *signal_members[4:],
            )
    elif scenario in {"usb-data-pair-crossed-fault", "usb-data-pair-crossed-control"}:
        references = ("J1", "U1")
        part_definitions = {
            "USB_A": (("1", "D+"), ("2", "D-"), ("3", "GND")),
            "USB_PHY": (("1", "UD+"), ("2", "UD-"), ("3", "VSS")),
        }
        part_by_reference = {"J1": "USB_A", "U1": "USB_PHY"}
        part_libraries = {"USB_A": "Connector", "USB_PHY": "Synthetic"}
        component_footprints = {"J1": "Synthetic:USB-A", "U1": "Synthetic:QFN"}
        if scenario == "usb-data-pair-crossed-fault":
            net_members = (
                ("DATA_A", (("J1", "1"), ("U1", "2"))),
                ("DATA_B", (("J1", "2"), ("U1", "1"))),
                ("BOARD_GND", (("J1", "3"), ("U1", "3"))),
            )
        else:
            net_members = (
                ("DATA_A", (("J1", "1"), ("U1", "1"))),
                ("DATA_B", (("J1", "2"), ("U1", "2"))),
                ("BOARD_GND", (("J1", "3"), ("U1", "3"))),
            )
    elif scenario in {"three-port-peer-power-fault", "three-port-peer-power-control"}:
        references = ("J1", "J2", "J3")
        pin_functions = (("1", "VBUS"), ("2", "SIGNAL"))
        pin_types["1"] = "power_in"
        if scenario == "three-port-peer-power-fault":
            power_members = (
                ("USB_VBUS", (("J1", "1"),)),
                ("SERIAL_VBUS", (("J2", "1"),)),
            )
        else:
            power_members = (("+5V", tuple((reference, "1") for reference in references)),)
        net_members = (
            *power_members,
            ("COMMON_SIGNAL", tuple((reference, "2") for reference in references)),
        )
    elif scenario in {"single-open-named-power-fault", "single-open-named-power-control"}:
        references = ("J1",)
        pin_functions = (("1", "VBUS"), ("2", "TX"))
        pin_types["1"] = "power_in"
        if scenario == "single-open-named-power-fault":
            net_members = (("UART_TX", (("J1", "2"),)),)
        else:
            net_members = (
                ("+5V", (("J1", "1"),)),
                ("UART_TX", (("J1", "2"),)),
            )
    elif scenario in {"single-open-named-return-fault", "single-open-named-return-control"}:
        references = ("J1",)
        pin_functions = (("1", "GND"), ("2", "TX"))
        if scenario == "single-open-named-return-fault":
            net_members = (("UART_TX", (("J1", "2"),)),)
        else:
            net_members = (
                ("GND", (("J1", "1"),)),
                ("UART_TX", (("J1", "2"),)),
            )
    else:
        raise ValueError(f"unsupported synthetic connector scenario: {scenario}")

    if not part_definitions:
        part_definitions = {"Port": tuple(pin_functions)}
        part_by_reference = {reference: "Port" for reference in references}
    for part, part_pins in part_definitions.items():
        library = part_libraries.get(part, "Synthetic")
        libpart = ET.SubElement(libparts, "libpart", lib=library, part=part)
        pins = ET.SubElement(libpart, "pins")
        for number, name in part_pins:
            ET.SubElement(
                pins,
                "pin",
                num=number,
                name=name,
                type=pin_types.get(number, "passive"),
            )

    for reference in references:
        component = ET.SubElement(components, "comp", ref=reference)
        ET.SubElement(component, "value").text = "Synthetic port"
        if reference in component_footprints:
            ET.SubElement(component, "footprint").text = component_footprints[reference]
        ET.SubElement(
            component,
            "libsource",
            lib=part_libraries.get(part_by_reference[reference], "Synthetic"),
            part=part_by_reference[reference],
        )

    nets = ET.SubElement(export, "nets")
    for code, (name, members) in enumerate(net_members, start=1):
        net = ET.SubElement(nets, "net", code=str(code), name=name)
        for reference, pin in members:
            ET.SubElement(net, "node", ref=reference, pin=pin)

    ET.indent(export, space="  ")
    return ET.tostring(export, encoding="utf-8", xml_declaration=True)


def synthetic_connector_native(
    root: Path,
    output: Path,
    cli: str,
    projects: Sequence[str],
    *,
    scenario: str = "two-port-split-ground",
) -> CheckAllSummary:
    """Write deterministic native-evidence stand-ins for connector gate tests."""
    return synthetic_native_netlist(
        root,
        output,
        cli,
        projects,
        _synthetic_netlist_xml(scenario),
    )


def synthetic_native_netlist(
    root: Path,
    output: Path,
    cli: str,
    projects: Sequence[str],
    netlist_xml: bytes,
) -> CheckAllSummary:
    """Write source-bound synthetic native evidence from a serialized netlist."""
    _ = cli, projects
    project_output = output / "controller"
    project_output.mkdir(parents=True)
    netlist = project_output / "netlist.xml"
    netlist.write_bytes(netlist_xml)
    evidence = CommandEvidence(
        argv=("synthetic-kicad-cli",),
        started_utc=datetime.now(UTC).isoformat(),
        returncode=0,
    )
    write_model(project_output / "netlist.command.json", evidence)
    config = load_config(root, "examples/projects/controller/project.json")
    current = hashes(root, config.source_roots)
    write_model(
        project_output / "summary.json",
        ValidationSummary(
            timestamp_utc=datetime.now(UTC).isoformat(),
            checked_commit="LOCAL_UNBOUND",
            project_id="controller",
            project_kind=config.kind,
            checks={
                "source_scope": CheckEvidence(status="PASS", source_hashes=current),
                "source_unchanged": CheckEvidence(status="PASS", source_hashes=current),
                "toolchain": CheckEvidence(
                    status="PASS",
                    observed_version=config.kicad_version,
                    image=config.image,
                ),
                "netlist": CheckEvidence(status="PASS", returncode=0),
            },
            status="PASS",
            artifacts_sha256={
                "netlist.xml": digest(netlist),
                "netlist.command.json": digest(project_output / "netlist.command.json"),
            },
        ),
    )
    summary = native_summary()
    write_model(output / "summary.json", summary)
    return summary


def synthetic_connector_validation(
    root: Path,
    request: NativeProjectValidationRequest,
    *,
    scenario: str = "two-port-split-ground",
) -> ValidationSummary:
    """Provide the synthetic native summary through the validation adapter."""
    synthetic_connector_native(
        root,
        request.output.parent,
        request.cli,
        ["controller"],
        scenario=scenario,
    )
    return read_model(request.output / "summary.json", ValidationSummary)


def connector_lint_policy(*, ignores: tuple[DesignLintIgnore, ...] = ()) -> DesignLintPolicy:
    """Disable unrelated lint evidence while retaining connector lint coverage."""
    return DesignLintPolicy(
        ignores=ignores,
        rules=(
            DesignLintRuleOverride(
                rule_id="pcb.schematic_component_inventory",
                mode="off",
                reason="Synthetic connector-verification tests isolate connector review from native PCB inventory",
            ),
            DesignLintRuleOverride(
                rule_id="pcb.schematic_pcb_dnp_mismatch",
                mode="off",
                reason="Synthetic connector-verification tests have no native PCB snapshot",
            ),
            DesignLintRuleOverride(
                rule_id="pcb.schematic_pcb_value_mismatch",
                mode="off",
                reason="Synthetic connector-verification tests have no native PCB value snapshot",
            ),
            DesignLintRuleOverride(
                rule_id="pcb.schematic_pcb_pad_net_mismatch",
                mode="off",
                reason="Synthetic connector-verification tests have no native PCB snapshot",
            ),
            DesignLintRuleOverride(
                rule_id="schematic.duplicate_value_property_conflict",
                mode="off",
                reason="Synthetic connector-verification tests isolate connector findings",
            ),
            DesignLintRuleOverride(
                rule_id="schematic.duplicate_footprint_property_conflict",
                mode="off",
                reason="Synthetic connector-verification tests isolate connector findings",
            ),
            DesignLintRuleOverride(
                rule_id="schematic.duplicate_datasheet_property_conflict",
                mode="off",
                reason="Synthetic connector-verification tests isolate connector findings",
            ),
            DesignLintRuleOverride(
                rule_id="schematic.duplicate_description_property_conflict",
                mode="off",
                reason="Synthetic connector-verification tests isolate connector findings",
            ),
        ),
    )


def create_connector_lint_project(path: Path) -> Path:
    """Create a public-template test checkout with unrelated lint rules isolated."""
    root = create_reference_project(path)
    contract_path = root / "examples/projects/controller/tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    write_model(
        contract_path,
        contract.model_copy(update={"design_lint": connector_lint_policy()}),
    )
    return root


def clear_connectivity_expectations(
    root: Path,
    *,
    design_lint: DesignLintPolicy | None = None,
) -> None:
    """Remove authored pin/net expectations without editing other contract sections."""
    contract_path = root / "examples/projects/controller/tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    validation = contract.validation.model_copy(update={"components": {}, "nets": {}})
    write_model(
        contract_path,
        contract.model_copy(update={"validation": validation, "design_lint": design_lint}),
    )


def verify_with_synthetic_connector_evidence(
    root: Path, *, scenario: str = "two-port-split-ground"
):
    def run_native(_root: Path, request: NativeProjectCheckRequest) -> CheckAllSummary:
        return synthetic_connector_native(
            _root,
            request.output,
            request.cli,
            request.project_ids or (),
            scenario=scenario,
        )

    with (
        runner_environment("10.0.0"),
        patch(
            "kicad_tooling.hwrepo.project_verification.run_native_project_check",
            side_effect=run_native,
        ),
    ):
        return verify(root, "controller", depth="native", runner="local")


def check_ci_with_synthetic_connector_evidence(
    root: Path,
    output_name: str,
    *,
    scenario: str = "two-port-split-ground",
):
    with patch(
        "kicad_tooling.hwrepo.native_project_check.validate_project",
        side_effect=lambda project_root, request: synthetic_connector_validation(
            project_root, request, scenario=scenario
        ),
    ):
        return check_all(
            root,
            root / "build" / output_name,
            "synthetic-kicad-cli",
            ["controller"],
        )


__all__ = [
    "check_ci_with_synthetic_connector_evidence",
    "clear_connectivity_expectations",
    "connector_lint_policy",
    "create_connector_lint_project",
    "create_reference_project",
    "synthetic_connector_native",
    "synthetic_native_netlist",
    "verify_with_synthetic_connector_evidence",
]
