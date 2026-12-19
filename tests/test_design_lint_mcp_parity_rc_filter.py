"""CLI/MCP parity for mapped RC filters and reviewed limits."""

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    ComponentIdentity,
    ConnectorInventoryReview,
    DesignLintPolicy,
    DesignLintReport,
    ProjectManifest,
    ProjectTestContract,
    ValidationSummary,
)
from kicad_tooling.hwrepo.rc_capacitor_voltage import RcCapacitorVoltageLimit
from kicad_tooling.hwrepo.rc_fault_resistor_stress import RcFaultResistorLimits
from kicad_tooling.hwrepo.rc_fault_source_current import RcFaultSourceCurrentLimits
from kicad_tooling.hwrepo.rc_filter_faults import RcFaultLimits
from kicad_tooling.hwrepo.rc_filter_models import RcFilterTerminations
from kicad_tooling.hwrepo.rc_passband import RcPassbandRequirement
from kicad_tooling.hwrepo.rc_resistor_power import RcResistorPowerLimit
from kicad_tooling.hwrepo.rc_settling import RcSettlingBudget
from kicad_tooling.hwrepo.rc_stopband import RcStopbandRequirement
from tests.mcp_parity_support import McpParityHarness, run_mcp_parity
from tests.test_rc_filters import rc_filter_map as synthetic_rc_filter_map

pytestmark = [
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
]


class _DesignLintMcpParityRcCases(McpParityHarness):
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
                            "fault_source_current_limits": RcFaultSourceCurrentLimits(
                                minimum_a=0, maximum_a=0.01, basis="Synthetic source fault limit"
                            ),
                            "fault_resistor_limits": RcFaultResistorLimits(
                                maximum_voltage_v=5,
                                maximum_power_w=0.1,
                                maximum_utilization_fraction=1,
                                basis="Synthetic fault stress",
                            ),
                            "fault_limits": RcFaultLimits(
                                input_minimum_v=0,
                                input_maximum_v=3.3,
                                minimum_output_v=0,
                                maximum_output_v=3.3,
                                basis="Synthetic fault window",
                            ),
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
            self.assertIsNotNone(
                complete.rc_filter_coverage.entries[0].fault_source_current_maximum_a
            )
            self.assertEqual(
                complete.rc_filter_coverage.entries[0].fault_resistor_voltage_maximum_v, 3.3
            )
            self.assertEqual(len(complete.rc_filter_coverage.entries[0].fault_results), 4)
            self.assertIsNotNone(complete.rc_filter_coverage.entries[0].loaded_dc_gain_minimum)
            self.assertAlmostEqual(
                complete.rc_filter_coverage.entries[0].calculated_corner_hz or 0,
                1591.55,
                delta=0.02,
            )

            self.assertIsNotNone(
                complete.rc_filter_coverage.entries[0].calculated_resistor_power_maximum_w
            )
            fault_limits = mapping.filters[0].fault_limits
            assert fault_limits is not None
            fault_map = mapping.model_copy(
                update={
                    "filters": (
                        mapping.filters[0].model_copy(
                            update={
                                "fault_limits": fault_limits.model_copy(
                                    update={"maximum_output_v": 1}
                                )
                            }
                        ),
                    )
                }
            )
            write_model(
                contract_path,
                contract.model_copy(
                    update={"design_lint": DesignLintPolicy(rc_filter_map=fault_map)}
                ),
            )
            fault_report = await compare("REVIEW", 1)
            self.assertTrue(
                any(
                    "capacitor_open" in issue
                    for issue in fault_report.rc_filter_coverage.entries[0].issues
                )
            )
            write_model(contract_path, contract.model_copy(update={"design_lint": policy}))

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
@pytest.mark.power_lint
@pytest.mark.design_lint_rule(rule_id="filter.rc_corner_mismatch")
def test_rc_filter_map_parity() -> None:
    run_mcp_parity(_DesignLintMcpParityRcCases, "_case_test_rc_filter_map_parity")
