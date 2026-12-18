"""Design-lint CLI/MCP parity cases: design lint mcp parity power paths."""

from __future__ import annotations

import pytest

pytestmark = [
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.power_lint,
]

import xml.etree.ElementTree as ET

from mcp import Client

from kicad_tooling.hwrepo.contracts import (
    read_model,
    write_model,
)
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    ComponentIdentity,
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
    DesignLintPolicy,
    DesignLintReport,
    DesignLintRuleOverride,
    ProjectManifest,
    ProjectTestContract,
    ValidationSummary,
)
from kicad_tooling.hwrepo.power_path_models import PowerPathMap
from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from tests.mcp_parity_support import (
    McpParityHarness,
    run_mcp_parity,
)
from tests.power_sequence_support import RULE_ID as POWER_SEQUENCE_RULE_ID
from tests.power_sequence_support import power_sequence_map as synthetic_power_sequence_map
from tests.power_sequence_support import (
    power_sequence_output_cycle_map as synthetic_power_sequence_output_cycle_map,
)
from tests.power_sequence_support import (
    power_sequence_output_cycle_netlist as synthetic_power_sequence_output_cycle_netlist,
)
from tests.test_power_paths import RULE_ID as POWER_PATH_RULE_ID
from tests.test_power_paths import power_path_map as synthetic_power_path_map


def _synthetic_power_policy(
    *,
    power_path_map: PowerPathMap | None = None,
    power_sequence_map: PowerSequenceMap | None = None,
) -> DesignLintPolicy:
    """Keep unrelated, unsupported schematic scans out of power parity cases."""
    return DesignLintPolicy(
        power_path_map=power_path_map,
        power_sequence_map=power_sequence_map,
        rules=tuple(
            DesignLintRuleOverride(
                rule_id=rule_id,
                mode="off",
                reason="Synthetic power parity does not include supported schematic-property evidence",
            )
            for rule_id in (
                "schematic.duplicate_datasheet_property_conflict",
                "schematic.duplicate_description_property_conflict",
                "schematic.duplicate_footprint_property_conflict",
                "schematic.duplicate_value_property_conflict",
            )
        ),
    )


class _DesignLintMcpParityPowerPathsCases(McpParityHarness):
    def _isolate_synthetic_power_project(
        self,
        *,
        connector_references: tuple[str, ...] = (),
    ) -> None:
        """Keep public-template connector policy out of synthetic rail cases."""
        manifest_path = self.island / "project.json"
        manifest = read_model(manifest_path, ProjectManifest)
        write_model(
            manifest_path,
            manifest.model_copy(
                update={
                    "component_identity": ComponentIdentity(required=False, part_ids=()),
                    "interfaces": (),
                    "connector_reviews": tuple(
                        ConnectorInterfaceReview(
                            reference=reference,
                            disposition="not_applicable",
                            basis="Synthetic parity case checks only mapped power topology",
                        )
                        for reference in connector_references
                    ),
                    "connector_inventory_review": ConnectorInventoryReview(
                        basis=(
                            "Synthetic parity fixture reviewed each listed connector reference; only mapped power topology is in scope"
                            if connector_references
                            else "Synthetic power-stage fixture contains no connector components"
                        )
                    ),
                }
            ),
        )

    async def _case_test_power_path_map_parity(self) -> None:
        """Compare a required ferrite path fault through the CLI and MCP adapters."""
        native = self.native_evidence()
        netlist = native.parent / "netlist.xml"

        def write_netlist(*, open_ferrite: bool) -> None:
            if open_ferrite:
                downstream_nets = (
                    '<net name="VLOAD"><node ref="U1" pin="3"/></net>'
                    '<net name="FLOATING"><node ref="FB1" pin="2"/></net>'
                )
            else:
                downstream_nets = (
                    '<net name="VLOAD"><node ref="FB1" pin="2"/><node ref="U1" pin="3"/></net>'
                )
            netlist.write_text(
                "<export><components>"
                '<comp ref="J1"><value>Synthetic source</value>'
                "<footprint>Synthetic:Conn2</footprint>"
                '<libsource lib="Synthetic" part="PowerInput"/></comp>'
                '<comp ref="FB1"><value>Ferrite bead</value>'
                "<footprint>Synthetic:0603</footprint>"
                '<libsource lib="Device" part="FerriteBead"/></comp>'
                '<comp ref="U1"><value>Synthetic controller</value>'
                "<footprint>Synthetic:QFN</footprint>"
                '<libsource lib="Synthetic" part="Controller"/></comp>'
                "</components><libparts>"
                '<libpart lib="Synthetic" part="PowerInput"><pins>'
                '<pin num="1" name="1" type="passive"/>'
                '<pin num="2" name="2" type="passive"/>'
                "</pins></libpart>"
                '<libpart lib="Device" part="FerriteBead"><pins>'
                '<pin num="1" name="1" type="passive"/>'
                '<pin num="2" name="2" type="passive"/>'
                "</pins></libpart>"
                '<libpart lib="Synthetic" part="Controller"><pins>'
                '<pin num="1" name="1" type="passive"/>'
                '<pin num="2" name="2" type="passive"/>'
                '<pin num="3" name="VDD" type="passive"/>'
                "</pins></libpart></libparts><nets>"
                '<net name="VIN"><node ref="J1" pin="1"/>'
                '<node ref="FB1" pin="1"/></net>'
                f"{downstream_nets}"
                "</nets></export>",
                encoding="utf-8",
            )
            summary = read_model(native, ValidationSummary)
            write_model(
                native,
                summary.model_copy(
                    update={
                        "artifacts_sha256": {
                            **summary.artifacts_sha256,
                            "netlist.xml": digest(netlist),
                        }
                    }
                ),
            )

        self._isolate_synthetic_power_project(connector_references=("J1",))
        contract_path = self.island / "tests/contract.json"
        contract = read_model(contract_path, ProjectTestContract)
        write_model(
            contract_path,
            contract.model_copy(
                update={
                    "design_lint": _synthetic_power_policy(
                        power_path_map=synthetic_power_path_map()
                    )
                }
            ),
        )

        async with Client(create_server(self.root), mode="legacy") as client:

            async def compare(*, fault: bool) -> DesignLintReport:
                write_netlist(open_ferrite=fault)
                exit_code = 1 if fault else 0
                cli = await self.cli(
                    "kicad_tooling.design_lint",
                    DesignLintReport,
                    "--project",
                    "controller",
                    "--native-summary",
                    str(native),
                    expected_exit=exit_code,
                )
                mcp = await self.call(
                    client,
                    "inspect_design_lint",
                    DesignLintReport,
                    {
                        "project_id": "controller",
                        "native_summary": native.relative_to(self.root).as_posix(),
                    },
                )
                self.assertEqual(cli, mcp)
                return mcp

            control = await compare(fault=False)
            self.assertEqual(control.status, "PASS", control.issues)
            self.assertNotIn(POWER_PATH_RULE_ID, {item.rule_id for item in control.findings})

            fault = await compare(fault=True)
            self.assertEqual(fault.status, "REVIEW", fault.issues)
            finding = next(item for item in fault.findings if item.rule_id == POWER_PATH_RULE_ID)
            self.assertEqual(finding.subject, "input-to-controller: required power path differs")

    async def _case_test_power_sequence_map_parity(self) -> None:
        """Compare a mapped sequence fault through native XML, CLI, and MCP."""
        self._isolate_synthetic_power_project()
        native = self.native_evidence()
        netlist = native.parent / "netlist.xml"

        def write_netlist(
            *, open_enable: bool, pullup: bool = False, bad_pullup: bool = False
        ) -> None:
            if open_enable:
                control_nets = (
                    '<net name="GOOD_A"><node ref="U1" pin="3"/></net>'
                    '<net name="FLOATING"><node ref="U2" pin="1"/></net>'
                )
            else:
                control_nets = (
                    '<net name="GOOD_A"><node ref="U1" pin="3"/><node ref="U2" pin="1"/></net>'
                )
            resistor = (
                '<comp ref="R1"><value>4k7</value><footprint>Synthetic:R0603</footprint>'
                '<libsource lib="Device" part="R"/></comp>'
                if pullup
                else ""
            )
            resistor_lib = (
                '<libpart lib="Device" part="R"><pins><pin num="1" name="1" type="passive"/>'
                '<pin num="2" name="2" type="passive"/></pins></libpart>'
                if pullup
                else ""
            )
            resistor_nets = '<net name="VIO"><node ref="R1" pin="2"/></net>' if pullup else ""
            if pullup:
                target = "WRONG_RAIL" if bad_pullup else "VIO"
                resistor_nets = f'<net name="{target}"><node ref="R1" pin="2"/></net>'
                control_nets = control_nets.replace("</net>", '<node ref="R1" pin="1"/></net>', 1)
            netlist.write_text(
                "<export><components>"
                f"{resistor}"
                '<comp ref="U1"><value>Synthetic regulator A</value>'
                "<footprint>Synthetic:SOT23-5</footprint><fields>"
                '<field name="PART_ID">SYNTH-REG-A</field></fields>'
                '<libsource lib="Synthetic" part="Regulator"/></comp>'
                '<comp ref="U2"><value>Synthetic regulator B</value>'
                "<footprint>Synthetic:SOT23-5</footprint><fields>"
                '<field name="PART_ID">SYNTH-REG-B</field></fields>'
                '<libsource lib="Synthetic" part="Regulator"/></comp>'
                "</components><libparts>"
                '<libpart lib="Synthetic" part="Regulator"><pins>'
                '<pin num="1" name="P1" type="passive"/>'
                '<pin num="2" name="P2" type="passive"/>'
                '<pin num="3" name="P3" type="passive"/>'
                f"</pins></libpart>{resistor_lib}</libparts><nets>"
                '<net name="CONTROL_ON"><node ref="U1" pin="1"/></net>'
                '<net name="RAIL_A"><node ref="U1" pin="2"/></net>'
                f"{control_nets}{resistor_nets}"
                '<net name="RAIL_B"><node ref="U2" pin="2"/></net>'
                "</nets></export>",
                encoding="utf-8",
            )
            summary = read_model(native, ValidationSummary)
            write_model(
                native,
                summary.model_copy(
                    update={
                        "artifacts_sha256": {
                            **summary.artifacts_sha256,
                            "netlist.xml": digest(netlist),
                        }
                    }
                ),
            )

        contract_path = self.island / "tests/contract.json"
        contract = read_model(contract_path, ProjectTestContract)
        sequence_data = synthetic_power_sequence_map().model_dump()
        sequence_data["stages"][0]["power_good"].update(
            native_function="P3", native_electrical_type="passive"
        )
        write_model(
            contract_path,
            contract.model_copy(
                update={
                    "design_lint": _synthetic_power_policy(
                        power_sequence_map=PowerSequenceMap.model_validate(sequence_data)
                    )
                }
            ),
        )

        async with Client(create_server(self.root), mode="legacy") as client:
            for open_enable, timing_fault in (
                (False, False),
                (True, False),
                (False, True),
                (False, "deadline"),
                (False, "pullup"),
                (False, "pullup-fault"),
                (False, "voltage-pass"),
                (False, "voltage-fault"),
                (False, "sink-pass"),
                (False, "sink-fault"),
                (False, "sink-only-pass"),
                (False, "sink-only-fault"),
                (False, "source-load-pass"),
                (False, "source-load-fault"),
                (False, "rise-pass"),
                (False, "rise-fault"),
                (False, "leakage-pass"),
                (False, "leakage-fault"),
                (False, "tolerance-pass"),
                (False, "tolerance-fault"),
                (False, "power-pass"),
                (False, "power-fault"),
                (False, "off-pass"),
                (False, "off-fault"),
                (False, "clamp-pass"),
                (False, "clamp-fault"),
            ):
                with self.subTest(open_enable=open_enable, timing_fault=timing_fault):
                    timing_data = sequence_data.copy()
                    if timing_fault in (
                        "pullup",
                        "pullup-fault",
                        "voltage-pass",
                        "voltage-fault",
                        "sink-pass",
                        "sink-fault",
                        "sink-only-pass",
                        "sink-only-fault",
                        "source-load-pass",
                        "source-load-fault",
                        "rise-pass",
                        "rise-fault",
                        "leakage-pass",
                        "leakage-fault",
                        "tolerance-pass",
                        "tolerance-fault",
                        "power-pass",
                        "power-fault",
                        "off-pass",
                        "off-fault",
                        "clamp-pass",
                        "clamp-fault",
                    ):
                        timing_data = PowerSequenceMap.model_validate(sequence_data).model_dump()
                        timing_data["stages"][0]["power_good_pullup"] = {
                            "reference": "R1",
                            "footprint": "Synthetic:R0603",
                            "supply_net": "VIO",
                            "minimum_ohms": 4700,
                            "maximum_ohms": 10000,
                            "basis": "Synthetic open-drain PG requirement",
                        }
                        if timing_fault in ("voltage-pass", "voltage-fault"):
                            timing_data["stages"][0]["power_good_pullup"]["supply_voltage"] = {
                                "minimum_v": 3.0,
                                "maximum_v": 3.3,
                                "maximum_drop_v": 0.1,
                                "source": "Synthetic supply",
                                "conditions": "Static load",
                            }
                            timing_data["dependencies"][0]["receiver_voltage"] = {
                                "high_required_v": 3.0 if timing_fault == "voltage-fault" else 2.9,
                                "absolute_maximum_v": 3.3,
                                "source": "Synthetic receiver",
                                "conditions": "Enabled",
                            }
                        if timing_fault in (
                            "sink-pass",
                            "sink-fault",
                            "sink-only-pass",
                            "sink-only-fault",
                            "source-load-pass",
                            "source-load-fault",
                        ):
                            timing_data["stages"][0]["power_good_pullup"]["supply_voltage"] = {
                                "minimum_v": 3.0,
                                "maximum_v": 3.3,
                                "maximum_drop_v": 0.1,
                                "source": "Synthetic supply",
                                "conditions": "Static load",
                            }
                            timing_data["stages"][0]["power_good_pullup"]["sink_limits"] = {
                                "low_minimum_v": 0,
                                "low_maximum_v": 0.4,
                                "sink_capacity_ma": 0.1
                                if timing_fault in ("sink-fault", "sink-only-fault")
                                else 1,
                                "source": "Synthetic sink",
                                "conditions": "Enabled",
                            }
                            timing_data["dependencies"][0]["receiver_low_limits"] = {
                                "absolute_minimum_v": 0,
                                "low_maximum_v": 0.4,
                                "source": "Synthetic receiver",
                                "conditions": "Enabled",
                            }
                            if timing_fault in ("sink-only-pass", "sink-only-fault"):
                                del timing_data["dependencies"][0]["receiver_low_limits"]
                            if timing_fault in ("source-load-pass", "source-load-fault"):
                                timing_data["stages"][0]["power_good_pullup"]["low_source_load"] = {
                                    "maximum_source_ma": 1
                                    if timing_fault == "source-load-fault"
                                    else 0,
                                    "source": "Synthetic external source",
                                    "conditions": "Low",
                                }
                        if timing_fault in (
                            "rise-pass",
                            "rise-fault",
                            "leakage-pass",
                            "leakage-fault",
                        ):
                            timing_data["stages"][0]["power_good_pullup"]["supply_voltage"] = {
                                "minimum_v": 3,
                                "maximum_v": 3.3,
                                "maximum_drop_v": 0,
                                "source": "Synthetic supply",
                                "conditions": "Static",
                            }
                            timing_data["dependencies"][0]["receiver_voltage"] = {
                                "high_required_v": 2.7,
                                "absolute_maximum_v": 3.3,
                                "source": "Synthetic receiver",
                                "conditions": "Enabled",
                            }
                            timing_data["dependencies"][0]["rise_time"] = {
                                "maximum_capacitance_pf": 100,
                                "initial_minimum_v": 0,
                                "maximum_rise_us": 1 if timing_fault == "rise-fault" else 3,
                                "source": "Synthetic capacitance",
                                "conditions": "Lumped RC",
                            }
                            if timing_fault in ("leakage-pass", "leakage-fault"):
                                timing_data["stages"][0]["power_good_pullup"]["high_leakage"] = {
                                    "maximum_sink_ua": 50 if timing_fault == "leakage-fault" else 0,
                                    "source": "Synthetic total leakage",
                                    "conditions": "Released output",
                                }
                        if timing_fault in ("tolerance-pass", "tolerance-fault"):
                            pullup = timing_data["stages"][0]["power_good_pullup"]
                            pullup["tolerance_percent"] = (
                                10 if timing_fault == "tolerance-fault" else 0
                            )
                            pullup["supply_voltage"] = {
                                "minimum_v": 3,
                                "maximum_v": 3.3,
                                "maximum_drop_v": 0,
                                "source": "Synthetic supply",
                                "conditions": "Static",
                            }
                            pullup["high_leakage"] = {
                                "maximum_sink_ua": 30,
                                "source": "Synthetic load",
                                "conditions": "High",
                            }
                            timing_data["dependencies"][0]["receiver_voltage"] = {
                                "high_required_v": 2.69,
                                "absolute_maximum_v": 3.3,
                                "source": "Synthetic receiver",
                                "conditions": "Enabled",
                            }
                        if timing_fault in ("power-pass", "power-fault"):
                            pullup = timing_data["stages"][0]["power_good_pullup"]
                            pullup["supply_voltage"] = {
                                "minimum_v": 3,
                                "maximum_v": 3.3,
                                "maximum_drop_v": 0,
                                "source": "Synthetic supply",
                                "conditions": "Static",
                            }
                            pullup["sink_limits"] = {
                                "low_minimum_v": 0,
                                "low_maximum_v": 0.4,
                                "sink_capacity_ma": 1,
                                "source": "Synthetic sink",
                                "conditions": "Asserted",
                            }
                            pullup["resistor_power_limit"] = {
                                "allowable_w": 0.001 if timing_fault == "power-fault" else 0.01,
                                "maximum_utilization_fraction": 1,
                                "source": "Synthetic derating",
                                "conditions": "Continuous",
                            }
                        if timing_fault in ("off-pass", "off-fault"):
                            timing_data["dependencies"][0]["power_off_limits"] = {
                                "pullup_maximum_v": 3.3 if timing_fault == "off-fault" else 0.2,
                                "receiver_absolute_maximum_v": 0.3,
                                "source": "Synthetic unpowered input rating",
                                "conditions": "Receiver supply off",
                            }
                        if timing_fault in ("clamp-pass", "clamp-fault"):
                            timing_data["dependencies"][0]["power_off_limits"] = {
                                "pullup_maximum_v": 0.2,
                                "receiver_absolute_maximum_v": 0.3,
                                "source": "Synthetic off state",
                                "conditions": "Receiver off",
                                "clamp_current": {
                                    "clamp_minimum_v": 0,
                                    "allowable_injection_ma": 0.01
                                    if timing_fault == "clamp-fault"
                                    else 1,
                                    "source": "Synthetic clamp",
                                    "conditions": "Receiver off",
                                },
                            }
                        write_model(
                            contract_path,
                            contract.model_copy(
                                update={
                                    "design_lint": _synthetic_power_policy(
                                        power_sequence_map=PowerSequenceMap.model_validate(
                                            timing_data
                                        )
                                    )
                                }
                            ),
                        )
                    elif timing_fault:
                        timing_data = PowerSequenceMap.model_validate(sequence_data).model_dump()
                        timing_data["stages"][0]["timing"] = {
                            "output_valid_latest_ms": 2,
                            "power_good_earliest_ms": 1,
                            "basis": "Synthetic startup bounds",
                        }
                        timing_data["dependencies"][0]["timing"] = {
                            "propagation_minimum_ms": 0,
                            "required_separation_ms": 0,
                            "basis": "Synthetic separation requirement",
                        }
                        if timing_fault == "deadline":
                            timing_data["stages"][0]["timing"].update(
                                power_good_earliest_ms=2, power_good_latest_ms=3
                            )
                            timing_data["dependencies"][0]["timing"].update(
                                propagation_maximum_ms=1, enable_deadline_ms=3
                            )
                        write_model(
                            contract_path,
                            contract.model_copy(
                                update={
                                    "design_lint": _synthetic_power_policy(
                                        power_sequence_map=PowerSequenceMap.model_validate(
                                            timing_data
                                        )
                                    )
                                }
                            ),
                        )
                    write_netlist(
                        open_enable=open_enable,
                        pullup=timing_fault
                        in (
                            "pullup",
                            "pullup-fault",
                            "voltage-pass",
                            "voltage-fault",
                            "sink-pass",
                            "sink-fault",
                            "sink-only-pass",
                            "sink-only-fault",
                            "source-load-pass",
                            "source-load-fault",
                            "rise-pass",
                            "rise-fault",
                            "leakage-pass",
                            "leakage-fault",
                            "tolerance-pass",
                            "tolerance-fault",
                            "power-pass",
                            "power-fault",
                            "off-pass",
                            "off-fault",
                            "clamp-pass",
                            "clamp-fault",
                        ),
                        bad_pullup=timing_fault == "pullup-fault",
                    )
                    cli = await self.cli(
                        "kicad_tooling.design_lint",
                        DesignLintReport,
                        "--project",
                        "controller",
                        "--native-summary",
                        str(native),
                        expected_exit=int(
                            bool(
                                open_enable
                                or timing_fault
                                not in (
                                    False,
                                    "pullup",
                                    "voltage-pass",
                                    "sink-pass",
                                    "sink-only-pass",
                                    "source-load-pass",
                                    "rise-pass",
                                    "leakage-pass",
                                    "tolerance-pass",
                                    "power-pass",
                                    "off-pass",
                                    "clamp-pass",
                                )
                            )
                        ),
                    )
                    mcp = await self.call(
                        client,
                        "inspect_design_lint",
                        DesignLintReport,
                        {
                            "project_id": "controller",
                            "native_summary": native.relative_to(self.root).as_posix(),
                        },
                    )
                    self.assertEqual(cli, mcp)
                    findings = [
                        item for item in mcp.findings if item.rule_id == POWER_SEQUENCE_RULE_ID
                    ]
                    self.assertEqual(
                        len(findings),
                        int(
                            bool(
                                open_enable
                                or timing_fault
                                not in (
                                    False,
                                    "pullup",
                                    "voltage-pass",
                                    "sink-pass",
                                    "sink-only-pass",
                                    "source-load-pass",
                                    "rise-pass",
                                    "leakage-pass",
                                    "tolerance-pass",
                                    "power-pass",
                                    "off-pass",
                                    "clamp-pass",
                                )
                            )
                        ),
                    )
                    self.assertEqual(
                        mcp.status,
                        "REVIEW"
                        if open_enable
                        or timing_fault
                        not in (
                            False,
                            "pullup",
                            "voltage-pass",
                            "sink-pass",
                            "sink-only-pass",
                            "source-load-pass",
                            "rise-pass",
                            "leakage-pass",
                            "tolerance-pass",
                            "power-pass",
                            "off-pass",
                            "clamp-pass",
                        )
                        else "PASS",
                    )
                    if timing_fault == "pullup-fault":
                        self.assertTrue(
                            any("R1 joins" in issue for issue in findings[0].evidence["issues"])
                        )
                    elif timing_fault == "off-fault":
                        self.assertTrue(
                            any(
                                "unpowered input" in issue
                                for issue in findings[0].evidence["issues"]
                            )
                        )
                    elif timing_fault == "clamp-fault":
                        self.assertTrue(
                            any(
                                "clamp injection" in issue
                                for issue in findings[0].evidence["issues"]
                            )
                        )
                    elif timing_fault == "rise-fault":
                        self.assertTrue(
                            any("modeled rise" in issue for issue in findings[0].evidence["issues"])
                        )
                    elif timing_fault == "leakage-fault":
                        self.assertTrue(
                            any(
                                "Synthetic total leakage" in issue
                                for issue in findings[0].evidence["issues"]
                            )
                        )
                    elif timing_fault == "tolerance-fault":
                        self.assertTrue(
                            any("input high" in issue for issue in findings[0].evidence["issues"])
                        )
                    elif timing_fault == "power-fault":
                        self.assertTrue(
                            any("dissipation" in issue for issue in findings[0].evidence["issues"])
                        )
                    elif timing_fault in ("sink-fault", "sink-only-fault", "source-load-fault"):
                        self.assertTrue(
                            any(
                                "sink capacity" in issue for issue in findings[0].evidence["issues"]
                            )
                        )
                    elif timing_fault == "voltage-fault":
                        self.assertTrue(
                            any("input high" in issue for issue in findings[0].evidence["issues"])
                        )
                    elif timing_fault and timing_fault not in (
                        "pullup",
                        "voltage-pass",
                        "sink-pass",
                        "sink-only-pass",
                        "source-load-pass",
                        "rise-pass",
                        "leakage-pass",
                        "tolerance-pass",
                        "power-pass",
                        "off-pass",
                        "clamp-pass",
                    ):
                        expected = (
                            "latest enable" if timing_fault == "deadline" else "earliest enable"
                        )
                        self.assertTrue(
                            any(expected in issue for issue in findings[0].evidence["issues"])
                        )
                    if open_enable:
                        self.assertEqual(
                            findings[0].subject,
                            "rail-b: required power-sequence stage differs",
                        )

    async def _case_test_mapped_output_to_enable_cycle_parity(self) -> None:
        """Compare an inferred mapped-endpoint cycle through CLI and MCP."""
        self._isolate_synthetic_power_project()
        native = self.native_evidence()
        netlist = native.parent / "netlist.xml"
        contract_path = self.island / "tests/contract.json"

        def write_case(*, cycle: bool) -> None:
            observed = synthetic_power_sequence_output_cycle_netlist(cycle=cycle)
            root = ET.Element("export")
            component_container = ET.SubElement(root, "components")
            for reference, component in observed.components.items():
                comp = ET.SubElement(component_container, "comp", ref=reference)
                ET.SubElement(comp, "value").text = component.value
                ET.SubElement(comp, "footprint").text = component.footprint
                fields = ET.SubElement(comp, "fields")
                ET.SubElement(fields, "field", name="PART_ID").text = component.part_id
                ET.SubElement(comp, "libsource", lib="Synthetic", part="Regulator")
            libparts = ET.SubElement(root, "libparts")
            libpart = ET.SubElement(libparts, "libpart", lib="Synthetic", part="Regulator")
            pins = ET.SubElement(libpart, "pins")
            for number, name in (("1", "EN"), ("2", "OUT"), ("3", "PG")):
                ET.SubElement(pins, "pin", num=number, name=name, type="passive")
            nets = ET.SubElement(root, "nets")
            for net_name, net_pins in sorted(observed.nets.items()):
                if not net_pins:
                    continue
                net = ET.SubElement(nets, "net", name=net_name)
                for pin in net_pins:
                    reference, number = pin.split(".", maxsplit=1)
                    ET.SubElement(net, "node", ref=reference, pin=number)
            netlist.write_bytes(ET.tostring(root, encoding="utf-8"))
            summary = read_model(native, ValidationSummary)
            write_model(
                native,
                summary.model_copy(
                    update={
                        "artifacts_sha256": {
                            **summary.artifacts_sha256,
                            "netlist.xml": digest(netlist),
                        }
                    }
                ),
            )
            contract = read_model(contract_path, ProjectTestContract)
            write_model(
                contract_path,
                contract.model_copy(
                    update={
                        "design_lint": _synthetic_power_policy(
                            power_sequence_map=synthetic_power_sequence_output_cycle_map(
                                cycle=cycle
                            )
                        )
                    }
                ),
            )

        async with Client(create_server(self.root), mode="legacy") as client:
            for cycle in (False, True):
                with self.subTest(cycle=cycle):
                    write_case(cycle=cycle)
                    cli = await self.cli(
                        "kicad_tooling.design_lint",
                        DesignLintReport,
                        "--project",
                        "controller",
                        "--native-summary",
                        str(native),
                        expected_exit=int(cycle),
                    )
                    mcp = await self.call(
                        client,
                        "inspect_design_lint",
                        DesignLintReport,
                        {
                            "project_id": "controller",
                            "native_summary": native.relative_to(self.root).as_posix(),
                        },
                    )
                    self.assertEqual(cli, mcp)
                    findings = [
                        item for item in mcp.findings if item.rule_id == POWER_SEQUENCE_RULE_ID
                    ]
                    self.assertEqual(len(findings), int(cycle))
                    self.assertEqual(mcp.status, "REVIEW" if cycle else "PASS")
                    if cycle:
                        self.assertEqual(
                            findings[0].evidence["observed_output_to_enable_cycle_stages"],
                            ("rail-a, rail-b",),
                        )


def test_power_path_map_parity() -> None:
    run_mcp_parity(_DesignLintMcpParityPowerPathsCases, "_case_test_power_path_map_parity")


def test_power_sequence_map_parity() -> None:
    run_mcp_parity(_DesignLintMcpParityPowerPathsCases, "_case_test_power_sequence_map_parity")


def test_mapped_output_to_enable_cycle_parity() -> None:
    run_mcp_parity(
        _DesignLintMcpParityPowerPathsCases, "_case_test_mapped_output_to_enable_cycle_parity"
    )
