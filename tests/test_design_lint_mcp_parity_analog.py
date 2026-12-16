"""Design-lint CLI/MCP parity cases: design lint mcp parity analog."""

from __future__ import annotations

import pytest

pytestmark = [
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
]

from mcp import Client

from kicad_tooling.hwrepo.contracts import (
    read_model,
    write_model,
)
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    ComponentIdentity,
    ConnectorInventoryReview,
    DesignLintPolicy,
    DesignLintReport,
    DesignLintRuleOverride,
    ProjectManifest,
    ProjectTestContract,
    ValidationSummary,
)
from kicad_tooling.hwrepo.rc_capacitor_voltage import RcCapacitorVoltageLimit
from kicad_tooling.hwrepo.rc_filter_models import RcFilterTerminations
from kicad_tooling.hwrepo.rc_passband import RcPassbandRequirement
from kicad_tooling.hwrepo.rc_resistor_power import RcResistorPowerLimit
from kicad_tooling.hwrepo.rc_settling import RcSettlingBudget
from kicad_tooling.hwrepo.rc_stopband import RcStopbandRequirement
from kicad_tooling.hwrepo.regulator_divider_power import RegulatorDividerPowerLimits
from kicad_tooling.hwrepo.regulator_feedback_models import FeedbackInputCurrentBounds
from tests.mcp_parity_support import (
    McpParityHarness,
    run_mcp_parity,
)
from tests.test_rc_filters import rc_filter_map as synthetic_rc_filter_map
from tests.test_regulator_feedback import (
    regulator_feedback_map as synthetic_regulator_feedback_map,
)


class _DesignLintMcpParityAnalogCases(McpParityHarness):
    async def _case_test_regulator_feedback_map_parity(self) -> None:
        """Compare the authored regulator-divider result through CLI and MCP."""
        native = self.native_evidence()
        netlist = native.parent / "netlist.xml"

        def write_netlist(*, upper_value: str) -> None:
            netlist.write_text(
                "<export><components>"
                '<comp ref="U1"><value>SYNTH-ADJ</value>'
                "<footprint>Synthetic:SOIC-8</footprint>"
                '<libsource lib="Synthetic" part="AdjustableRegulator"/></comp>'
                f'<comp ref="R1"><value>{upper_value}</value>'
                "<footprint>Synthetic:0603</footprint>"
                '<libsource lib="Device" part="R"/></comp>'
                '<comp ref="R2"><value>33k</value>'
                "<footprint>Synthetic:0603</footprint>"
                '<libsource lib="Device" part="R"/></comp>'
                "</components><libparts>"
                '<libpart lib="Synthetic" part="AdjustableRegulator"><pins>'
                '<pin num="1" name="OUT" type="passive"/>'
                '<pin num="2" name="FB" type="input"/>'
                '<pin num="3" name="VIN" type="power_in"/>'
                '<pin num="4" name="GND" type="power_in"/>'
                "</pins></libpart>"
                '<libpart lib="Device" part="R"><pins>'
                '<pin num="1" name="1" type="passive"/>'
                '<pin num="2" name="2" type="passive"/>'
                "</pins></libpart></libparts><nets>"
                '<net name="REG_OUT"><node ref="U1" pin="1"/>'
                '<node ref="R1" pin="1"/></net>'
                '<net name="FB"><node ref="U1" pin="2"/>'
                '<node ref="R1" pin="2"/><node ref="R2" pin="1"/></net>'
                '<net name="GND"><node ref="R2" pin="2"/>'
                '<node ref="U1" pin="4"/></net>'
                '<net name="VIN"><node ref="U1" pin="3"/></net>'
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

        write_netlist(upper_value="220k")
        manifest_path = self.island / "project.json"
        manifest = read_model(manifest_path, ProjectManifest)
        write_model(
            manifest_path,
            manifest.model_copy(
                update={
                    "component_identity": ComponentIdentity(required=False, part_ids=()),
                    "interfaces": (),
                    "connector_reviews": (),
                    "connector_inventory_review": ConnectorInventoryReview(
                        basis="Synthetic source has no external connector interfaces"
                    ),
                }
            ),
        )
        contract_path = self.island / "tests/contract.json"
        contract = read_model(contract_path, ProjectTestContract)
        mapping = synthetic_regulator_feedback_map()
        (requirement,) = mapping.regulators
        mapping = mapping.model_copy(
            update={
                "regulators": (
                    requirement.model_copy(
                        update={
                            "power_limits": RegulatorDividerPowerLimits(
                                upper_allowable_w=1e-6,
                                lower_allowable_w=1e-6,
                                maximum_utilization_fraction=0.8,
                                basis="Synthetic power limit",
                            ),
                            "feedback_input_current": FeedbackInputCurrentBounds(
                                minimum_a=0, maximum_a=1e-6, basis="Synthetic FB current limits"
                            ),
                            "upper_resistor": requirement.upper_resistor.model_copy(
                                update={
                                    "tolerance_percent": 1.0,
                                    "tolerance_basis": "Synthetic upper",
                                }
                            ),
                            "lower_resistor": requirement.lower_resistor.model_copy(
                                update={
                                    "tolerance_percent": 1.0,
                                    "tolerance_basis": "Synthetic lower",
                                }
                            ),
                        }
                    ),
                )
            }
        )
        policy = DesignLintPolicy(regulator_feedback_map=mapping)
        write_model(contract_path, contract.model_copy(update={"design_lint": policy}))

        async with Client(create_server(self.root), mode="legacy") as client:

            async def compare(expected_status: str, exit_code: int) -> DesignLintReport:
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
                self.assertEqual(mcp.status, expected_status, mcp.issues)
                return mcp

            out_of_range = await compare("REVIEW", 1)
            entry = out_of_range.regulator_feedback_coverage.entries[0]
            self.assertEqual(entry.status, "OUT_OF_RANGE")
            self.assertEqual(entry.nominal_resistance_ohms["R1"], 220000.0)
            self.assertEqual(entry.resistor_tolerance_percent, {"R1": 1.0, "R2": 1.0})
            self.assertIsNotNone(entry.calculated_upper_power_maximum_w)
            self.assertIsNotNone(entry.calculated_lower_power_maximum_w)
            self.assertIsNotNone(entry.feedback_input_current)
            self.assertEqual(entry.feedback_input_current.maximum_a, 1e-6)
            self.assertEqual(
                next(
                    item.evidence["power_basis"]
                    for item in out_of_range.findings
                    if item.rule_id == "power.regulator_feedback_mismatch"
                ),
                ("Synthetic power limit",),
            )
            self.assertIn(
                "formula",
                next(
                    item.evidence
                    for item in out_of_range.findings
                    if item.rule_id == "power.regulator_feedback_mismatch"
                ),
            )

            blocking_policy = policy.model_copy(
                update={
                    "rules": (
                        DesignLintRuleOverride(
                            rule_id="power.regulator_feedback_mismatch",
                            mode="block",
                            reason="Synthetic output range is a reviewed requirement",
                        ),
                    )
                }
            )
            write_model(contract_path, contract.model_copy(update={"design_lint": blocking_policy}))
            blocked = await compare("FAIL", 1)
            self.assertEqual(
                next(
                    item
                    for item in blocked.findings
                    if item.rule_id == "power.regulator_feedback_mismatch"
                ).mode,
                "block",
            )

    async def _case_test_rc_filter_map_parity(self) -> None:
        """Compare an authored RC filter and a source value mutation through CLI and MCP."""
        manifest_path = self.island / "project.json"
        manifest = read_model(manifest_path, ProjectManifest)
        write_model(manifest_path, manifest.model_copy(update={"toolchain_id": "kicad-10.0.5"}))
        native = self.native_evidence()
        netlist = native.parent / "netlist.xml"

        def write_netlist(*, capacitor_value: str) -> None:
            netlist.write_text(
                "<export><components>"
                '<comp ref="R1"><value>1k</value>'
                '<fields><field name="PART_ID">RES-SYNTHETIC</field></fields>'
                "<footprint>Synthetic:0603</footprint>"
                '<libsource lib="Device" part="R"/></comp>'
                f'<comp ref="C1"><value>{capacitor_value}</value>'
                '<fields><field name="PART_ID">CAP-SYNTHETIC</field></fields>'
                "<footprint>Synthetic:0603</footprint>"
                '<libsource lib="Device" part="C"/></comp>'
                "</components><libparts>"
                '<libpart lib="Device" part="R"><pins>'
                '<pin num="1" name="1" type="passive"/>'
                '<pin num="2" name="2" type="passive"/>'
                "</pins></libpart>"
                '<libpart lib="Device" part="C"><pins>'
                '<pin num="1" name="1" type="passive"/>'
                '<pin num="2" name="2" type="passive"/>'
                "</pins></libpart></libparts><nets>"
                '<net name="FILTER_IN"><node ref="R1" pin="1"/></net>'
                '<net name="FILTER_OUT"><node ref="R1" pin="2"/>'
                '<node ref="C1" pin="1"/></net>'
                '<net name="GND"><node ref="C1" pin="2"/></net>'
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

        write_netlist(capacitor_value="100nF")
        manifest_path = self.island / "project.json"
        manifest = read_model(manifest_path, ProjectManifest)
        write_model(
            manifest_path,
            manifest.model_copy(
                update={
                    "component_identity": ComponentIdentity(required=False, part_ids=()),
                    "interfaces": (),
                    "connector_reviews": (),
                    "connector_inventory_review": ConnectorInventoryReview(
                        basis="Synthetic source has no external connector interfaces"
                    ),
                }
            ),
        )
        contract_path = self.island / "tests/contract.json"
        contract = read_model(contract_path, ProjectTestContract)
        mapping = synthetic_rc_filter_map()
        (filter_requirement,) = mapping.filters
        mapping = mapping.model_copy(
            update={
                "filters": (
                    filter_requirement.model_copy(
                        update={
                            "resistor_tolerance_percent": 1.0,
                            "capacitor_tolerance_percent": 1.0,
                            "tolerance_basis": "Synthetic RC limits",
                            "terminations": RcFilterTerminations(
                                source_minimum_ohms=0,
                                source_maximum_ohms=0,
                                load_minimum_ohms=1e9,
                                load_maximum_ohms=1e9,
                                basis="Synthetic terminations",
                            ),
                            "minimum_dc_gain": 0.99,
                            "maximum_dc_gain": 1.0,
                            "dc_gain_basis": "Synthetic gain window",
                            "passband": RcPassbandRequirement(
                                frequency_hz=100,
                                minimum_gain=0.95,
                                basis="Synthetic passband limit",
                            ),
                            "stopband": RcStopbandRequirement(
                                frequency_hz=10000,
                                maximum_gain=0.3,
                                basis="Synthetic stopband limit",
                            ),
                            "settling_budget": RcSettlingBudget(
                                required_time_constants=5,
                                maximum_settling_ns=1000000,
                                basis="Synthetic settling budget",
                            ),
                            "capacitor_voltage_limit": RcCapacitorVoltageLimit(
                                maximum_input_voltage_v=2,
                                allowable_v=3,
                                maximum_utilization_fraction=0.8,
                                basis="Synthetic capacitor limit",
                            ),
                            "power_limit": RcResistorPowerLimit(
                                maximum_input_voltage_v=2,
                                allowable_w=0.01,
                                maximum_utilization_fraction=0.8,
                                basis="Synthetic power limit",
                            ),
                            "expected_capacitor_signal_function": "1",
                            "expected_capacitor_reference_function": "2",
                            "expected_resistor_part_id": "RES-SYNTHETIC",
                            "expected_capacitor_part_id": "CAP-SYNTHETIC",
                        }
                    ),
                )
            }
        )
        policy = DesignLintPolicy(rc_filter_map=mapping)
        write_model(contract_path, contract.model_copy(update={"design_lint": policy}))

        async with Client(create_server(self.root), mode="legacy") as client:

            async def compare(expected_status: str, exit_code: int) -> DesignLintReport:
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
                self.assertEqual(mcp.status, expected_status, mcp.issues)
                return mcp

            complete = await compare("PASS", 0)
            self.assertEqual(complete.rc_filter_coverage.entries[0].status, "COMPLETE")
            self.assertIsNotNone(
                complete.rc_filter_coverage.entries[0].calculated_corner_minimum_hz
            )
            self.assertIsNotNone(complete.rc_filter_coverage.entries[0].loaded_corner_minimum_hz)
            self.assertIsNotNone(complete.rc_filter_coverage.entries[0].loaded_dc_gain_minimum)
            self.assertAlmostEqual(
                complete.rc_filter_coverage.entries[0].calculated_corner_hz or 0,
                1591.55,
                delta=0.02,
            )

            self.assertIsNotNone(
                complete.rc_filter_coverage.entries[0].calculated_resistor_power_maximum_w
            )
            limited = mapping.model_copy(
                update={
                    "filters": (
                        mapping.filters[0].model_copy(
                            update={
                                "capacitor_voltage_limit": RcCapacitorVoltageLimit(
                                    maximum_input_voltage_v=2,
                                    allowable_v=3,
                                    maximum_utilization_fraction=0.8,
                                    basis="Synthetic capacitor limit",
                                ),
                                "power_limit": RcResistorPowerLimit(
                                    maximum_input_voltage_v=2,
                                    allowable_w=1e-16,
                                    maximum_utilization_fraction=0.8,
                                    basis="Synthetic power limit",
                                ),
                            }
                        ),
                    )
                }
            )
            write_model(
                contract_path,
                contract.model_copy(
                    update={"design_lint": DesignLintPolicy(rc_filter_map=limited)}
                ),
            )
            power_fault = await compare("REVIEW", 1)
            finding = next(
                item for item in power_fault.findings if item.rule_id == "filter.rc_corner_mismatch"
            )
            self.assertEqual(finding.evidence["resistor_power_basis"], ("Synthetic power limit",))
            write_model(contract_path, contract.model_copy(update={"design_lint": policy}))
            voltage_limited = mapping.model_copy(
                update={
                    "filters": (
                        mapping.filters[0].model_copy(
                            update={
                                "capacitor_voltage_limit": RcCapacitorVoltageLimit(
                                    maximum_input_voltage_v=2,
                                    allowable_v=1,
                                    maximum_utilization_fraction=0.8,
                                    basis="Synthetic capacitor limit",
                                )
                            }
                        ),
                    )
                }
            )
            write_model(
                contract_path,
                contract.model_copy(
                    update={"design_lint": DesignLintPolicy(rc_filter_map=voltage_limited)}
                ),
            )
            voltage_fault = await compare("REVIEW", 1)
            finding = next(
                item
                for item in voltage_fault.findings
                if item.rule_id == "filter.rc_corner_mismatch"
            )
            self.assertEqual(
                finding.evidence["capacitor_voltage_basis"], ("Synthetic capacitor limit",)
            )
            write_model(contract_path, contract.model_copy(update={"design_lint": policy}))
            settling_limited = mapping.model_copy(
                update={
                    "filters": (
                        mapping.filters[0].model_copy(
                            update={
                                "settling_budget": RcSettlingBudget(
                                    required_time_constants=5,
                                    maximum_settling_ns=1,
                                    basis="Synthetic settling budget",
                                )
                            }
                        ),
                    )
                }
            )
            write_model(
                contract_path,
                contract.model_copy(
                    update={"design_lint": DesignLintPolicy(rc_filter_map=settling_limited)}
                ),
            )
            settling_fault = await compare("REVIEW", 1)
            finding = next(
                item
                for item in settling_fault.findings
                if item.rule_id == "filter.rc_corner_mismatch"
            )
            self.assertEqual(finding.evidence["settling_basis"], ("Synthetic settling budget",))
            write_model(contract_path, contract.model_copy(update={"design_lint": policy}))
            stopband_limited = mapping.model_copy(
                update={
                    "filters": (
                        mapping.filters[0].model_copy(
                            update={
                                "stopband": RcStopbandRequirement(
                                    frequency_hz=10000,
                                    maximum_gain=0.01,
                                    basis="Synthetic stopband limit",
                                )
                            }
                        ),
                    )
                }
            )
            write_model(
                contract_path,
                contract.model_copy(
                    update={"design_lint": DesignLintPolicy(rc_filter_map=stopband_limited)}
                ),
            )
            stopband_fault = await compare("REVIEW", 1)
            finding = next(
                item
                for item in stopband_fault.findings
                if item.rule_id == "filter.rc_corner_mismatch"
            )
            self.assertEqual(finding.evidence["stopband_basis"], ("Synthetic stopband limit",))
            write_model(contract_path, contract.model_copy(update={"design_lint": policy}))
            passband_limited = mapping.model_copy(
                update={
                    "filters": (
                        mapping.filters[0].model_copy(
                            update={
                                "passband": RcPassbandRequirement(
                                    frequency_hz=100,
                                    minimum_gain=1,
                                    basis="Synthetic passband limit",
                                )
                            }
                        ),
                    )
                }
            )
            write_model(
                contract_path,
                contract.model_copy(
                    update={"design_lint": DesignLintPolicy(rc_filter_map=passband_limited)}
                ),
            )
            passband_fault = await compare("REVIEW", 1)
            finding = next(
                item
                for item in passband_fault.findings
                if item.rule_id == "filter.rc_corner_mismatch"
            )
            self.assertEqual(finding.evidence["passband_basis"], ("Synthetic passband limit",))
            write_model(contract_path, contract.model_copy(update={"design_lint": policy}))
            write_netlist(capacitor_value="220nF")
            changed = await compare("REVIEW", 1)
            self.assertEqual(changed.rc_filter_coverage.entries[0].status, "OUT_OF_RANGE")
            self.assertTrue(
                any(item.rule_id == "filter.rc_corner_mismatch" for item in changed.findings)
            )


@pytest.mark.component_lint
def test_rc_filter_map_parity() -> None:
    run_mcp_parity(_DesignLintMcpParityAnalogCases, "_case_test_rc_filter_map_parity")
