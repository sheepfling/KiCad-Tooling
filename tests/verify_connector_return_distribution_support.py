"""Project and gate adapters for connector return-distribution regressions."""

from __future__ import annotations

import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

from kicad_tooling.check_all import check_all
from kicad_tooling.hwrepo.connector_coverage_models import ConnectorReviewsDocument
from kicad_tooling.hwrepo.connector_return_distribution_models import (
    ConnectorReturnDistributionMap,
    ConnectorReturnDistributionRequirement,
)
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import (
    DesignLintReport,
    DesignLintRuleOverride,
    InterfacesCatalog,
    ProjectManifest,
    ValidationSummary,
)
from kicad_tooling.hwrepo.native_project_check_models import NativeProjectCheckRequest
from kicad_tooling.hwrepo.native_project_validation_models import NativeProjectValidationRequest
from kicad_tooling.verify import verify
from tests.verify_design_lint_support import (
    clear_connectivity_expectations,
    connector_lint_policy,
    create_connector_lint_project,
    synthetic_native_netlist,
)
from tests.verify_support import runner_environment

CONTRACT_PATH = Path("examples/projects/controller/tests/contract.json")
MANIFEST_PATH = Path("examples/projects/controller/project.json")
FIXTURES = Path(__file__).parent / "fixtures/design_lint/connector-return-distribution-gate"
USB_FIXTURES = Path(__file__).parent / "fixtures/design_lint/usb-threeport-peer-reference-native"


def _distribution_map(
    maximum_ratio: float,
    minimum_connected_return_pins: int | None = None,
    allowed_return_nets: tuple[str, ...] = (),
    require_common_return_net: bool = False,
    require_shared_return_net: bool = False,
    count_connected_returns_for_ratio: bool = False,
    include_below_scope_in_shared_return: bool = False,
    minimum_signal_pin_count: int = 2,
) -> ConnectorReturnDistributionMap:
    return ConnectorReturnDistributionMap(
        requirements=(
            ConnectorReturnDistributionRequirement(
                id="usb-contact-allocation",
                interface_id="synthetic-usb-port",
                minimum_signal_pin_count=minimum_signal_pin_count,
                maximum_signal_to_return_ratio=maximum_ratio,
                minimum_connected_return_pins=minimum_connected_return_pins,
                allowed_return_nets=allowed_return_nets,
                require_common_return_net=require_common_return_net,
                require_shared_return_net=require_shared_return_net,
                count_connected_returns_for_ratio=count_connected_returns_for_ratio,
                include_below_scope_in_shared_return=include_below_scope_in_shared_return,
                basis="Synthetic authored USB contact allocation threshold",
            ),
        )
    )


def connector_return_netlist_xml(
    *, split_return: bool = True, open_return: bool = False, dnp_connector: bool = False
) -> bytes:
    export = ET.Element("export")
    components = ET.SubElement(export, "components")
    for reference, library, part, value, footprint in (
        ("J1", "Connector", "USB_A", "USB_A", "USB-A"),
        ("J2", "Connector", "USB_A", "USB_A", "USB-A"),
        ("J3", "Connector", "USB_A", "USB_A", "USB-A"),
        ("U1", "Synthetic", "UsbHub", "UsbHub", "QFN"),
    ):
        component = ET.SubElement(components, "comp", ref=reference)
        ET.SubElement(component, "value").text = value
        ET.SubElement(component, "footprint").text = f"Synthetic:{footprint}"
        ET.SubElement(component, "libsource", lib=library, part=part)
        if dnp_connector and reference == "J3":
            ET.SubElement(component, "property", name="dnp", value="true")

    libparts = ET.SubElement(export, "libparts")
    definitions = {
        ("Connector", "USB_A"): (("1", "D+"), ("2", "D-"), ("4", "GND")),
        ("Synthetic", "UsbHub"): (
            ("1", "USB1D+"),
            ("2", "USB1D-"),
            ("3", "AGND"),
            ("4", "USB2D+"),
            ("5", "USB2D-"),
            ("6", "USB3D+"),
            ("7", "USB3D-"),
        ),
    }
    for (library, part), pin_definitions in definitions.items():
        pins = ET.SubElement(ET.SubElement(libparts, "libpart", lib=library, part=part), "pins")
        for number, name in pin_definitions:
            ET.SubElement(pins, "pin", num=number, name=name, type="passive")

    signal_connections = (
        ("USB1_DP", (("J1", "1"), ("U1", "1"))),
        ("USB1_DM", (("J1", "2"), ("U1", "2"))),
        ("USB2_DP", (("J2", "1"), ("U1", "4"))),
        ("USB2_DM", (("J2", "2"), ("U1", "5"))),
        ("USB3_DP", (("J3", "1"), ("U1", "6"))),
        ("USB3_DM", (("J3", "2"), ("U1", "7"))),
    )
    return_connections = (
        (("BOARD_GND", (("J1", "4"), ("J2", "4"), ("J3", "4"), ("U1", "3"))),)
        if not split_return
        else (
            ("BOARD_GND", (("J1", "4"), ("J2", "4"), ("U1", "3"))),
            ("USB3_GND", (("J3", "4"),)),
        )
    )
    nets = ET.SubElement(export, "nets")
    for code, (name, members) in enumerate((*signal_connections, *return_connections), start=1):
        net = ET.SubElement(nets, "net", code=str(code), name=name)
        for reference, pin in members:
            if open_return and (reference, pin) == ("J3", "4"):
                continue
            ET.SubElement(net, "node", ref=reference, pin=pin)
    ET.indent(export, space="  ")
    return ET.tostring(export, encoding="utf-8", xml_declaration=True)


def create_project(
    path: Path,
    *,
    maximum_ratio: float | None = 1.0,
    mode: str | None = None,
    split_return: bool = True,
    minimum_connected_return_pins: int | None = None,
    allowed_return_nets: tuple[str, ...] = (),
    require_common_return_net: bool = False,
    require_shared_return_net: bool = False,
    count_connected_returns_for_ratio: bool = False,
    include_below_scope_in_shared_return: bool = False,
    minimum_signal_pin_count: int = 2,
    open_return: bool = False,
    dnp_connector: bool = False,
) -> Path:
    """Create a public-template checkout with authored USB roles and a threshold."""
    root = create_connector_lint_project(path)
    policy = connector_lint_policy()
    overrides = (
        *policy.rules,
        DesignLintRuleOverride(
            rule_id="connector.repeated_pin_function",
            mode="off",
            reason="This gate measures authored contact allocation only.",
        ),
        DesignLintRuleOverride(
            rule_id="protection.unreviewed_interface_pin",
            mode="off",
            reason="Protection evidence is outside this contact-allocation regression.",
        ),
        DesignLintRuleOverride(
            rule_id="net.numbered_returns",
            mode="off",
            reason="This gate does not evaluate net-name families.",
        ),
    )
    if mode is not None:
        overrides = (
            *overrides,
            DesignLintRuleOverride(
                rule_id="connector.return_distribution",
                mode=mode,
                reason="Synthetic project tests configured lint policy behavior.",
            ),
        )
    policy = policy.model_copy(
        update={
            "rules": overrides,
            "connector_return_distribution_map": (
                None
                if maximum_ratio is None
                else _distribution_map(
                    maximum_ratio,
                    minimum_connected_return_pins,
                    allowed_return_nets,
                    require_common_return_net,
                    require_shared_return_net,
                    count_connected_returns_for_ratio,
                    include_below_scope_in_shared_return,
                    minimum_signal_pin_count,
                )
            ),
        }
    )
    clear_connectivity_expectations(root, design_lint=policy)

    schematic = root / "examples/projects/controller/kicad/controller.kicad_sch"
    source_name = "fault.kicad_sch" if split_return else "control.kicad_sch"
    shutil.copyfile(USB_FIXTURES / source_name, schematic)
    fixture_catalog = read_model(FIXTURES / "interfaces.json", InterfacesCatalog)
    connector_reviews = read_model(FIXTURES / "connector-reviews.json", ConnectorReviewsDocument)
    shutil.copyfile(FIXTURES / "interfaces.json", root / "catalog/interfaces.json")

    manifest_path = root / MANIFEST_PATH
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "interfaces": tuple(item.id for item in fixture_catalog.interfaces),
                "connector_reviews": connector_reviews.connector_reviews,
                "connector_inventory_review": connector_reviews.inventory_review,
            }
        ),
    )
    root.joinpath("build").mkdir(exist_ok=True)
    (root / "build" / "connector-return-distribution.xml").write_bytes(
        connector_return_netlist_xml(
            split_return=split_return, open_return=open_return, dnp_connector=dnp_connector
        )
    )
    return root


def verify_project(root: Path):
    """Run native-depth verify through its normal pipeline with synthetic evidence."""

    def native(project_root: Path, request: NativeProjectCheckRequest):
        return synthetic_native_netlist(
            project_root,
            request.output,
            request.cli,
            request.project_ids or ("controller",),
            (project_root / "build/connector-return-distribution.xml").read_bytes(),
        )

    with (
        runner_environment("10.0.0"),
        patch(
            "kicad_tooling.hwrepo.project_verification.run_native_project_check", side_effect=native
        ),
    ):
        return verify(root, "controller", depth="native", runner="local")


def check_all_project(root: Path, output_name: str):
    """Run check-all through its normal pipeline with the same synthetic evidence."""

    def validate(project_root: Path, request: NativeProjectValidationRequest) -> ValidationSummary:
        synthetic_native_netlist(
            project_root,
            request.output.parent,
            request.cli,
            ("controller",),
            (project_root / "build/connector-return-distribution.xml").read_bytes(),
        )
        return read_model(request.output / "summary.json", ValidationSummary)

    output = root / "build" / output_name
    with patch("kicad_tooling.hwrepo.native_project_check.validate_project", side_effect=validate):
        summary = check_all(root, output, "synthetic-kicad-cli", ["controller"])
    report = read_model(output / "controller/design-lint.json", DesignLintReport)
    return summary, report


def gate_report(gate: str, root: Path, name: str):
    """Run either project gate and return its design lint report."""
    if gate == "verify":
        report = verify_project(root)
        assert report.design_lint is not None
        return report.design_lint
    summary, report = check_all_project(root, name)
    assert summary.status in {"PASS", "FAIL"}
    return report


__all__ = ["check_all_project", "create_project", "gate_report", "verify_project"]
