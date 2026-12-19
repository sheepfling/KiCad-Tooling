"""CLI/MCP parity for project-mapped signal-divider coverage."""

from __future__ import annotations

import pytest

pytestmark = [
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
]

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
from kicad_tooling.hwrepo.signal_divider_clamp import SignalDividerUpperClamp
from kicad_tooling.hwrepo.signal_divider_faults import SignalDividerFaultLimits
from kicad_tooling.hwrepo.signal_divider_lower_clamp import SignalDividerLowerClamp
from kicad_tooling.hwrepo.signal_divider_models import (
    SignalDividerAcquisitionBudget,
    SignalDividerDrivingResistance,
    SignalDividerInputCurrent,
    SignalDividerSourceResistance,
)
from kicad_tooling.hwrepo.signal_divider_source_load import SignalDividerSourceLoadLimits
from tests.design_lint_fixtures.signal_divider import signal_divider_map
from tests.mcp_parity_support import McpParityHarness, run_mcp_parity


class _SignalDividerParityCases(McpParityHarness):
    async def _case_test_signal_divider_map_parity(self) -> None:
        # This control exercises the exact version supported by schematic scans.
        manifest_path = self.island / "project.json"
        manifest = read_model(manifest_path, ProjectManifest)
        write_model(manifest_path, manifest.model_copy(update={"toolchain_id": "kicad-10.0.5"}))
        native = self.native_evidence()
        netlist = native.parent / "netlist.xml"

        def write_netlist(*, top_value: str) -> None:
            netlist.write_text(
                "<export><components>"
                '<comp ref="U1"><value>SYNTH-ANALOG</value>'
                "<footprint>Synthetic:SOIC-8</footprint>"
                '<libsource lib="Synthetic" part="AnalogMonitor"/></comp>'
                f'<comp ref="R1"><value>{top_value}</value>'
                "<footprint>Synthetic:0603</footprint>"
                '<libsource lib="Device" part="R"/></comp>'
                '<comp ref="R2"><value>33k</value>'
                "<footprint>Synthetic:0603</footprint>"
                '<libsource lib="Device" part="R"/></comp>'
                "</components><libparts>"
                '<libpart lib="Synthetic" part="AnalogMonitor"><pins>'
                '<pin num="1" name="VREF_OUT" type="output"/>'
                '<pin num="2" name="ADC_IN" type="input"/>'
                "</pins></libpart>"
                '<libpart lib="Device" part="R"><pins>'
                '<pin num="1" name="1" type="passive"/>'
                '<pin num="2" name="2" type="passive"/>'
                "</pins></libpart></libparts><nets>"
                '<net name="SENSOR_OUT"><node ref="U1" pin="1"/>'
                '<node ref="R1" pin="1"/></net>'
                '<net name="ADC_IN"><node ref="U1" pin="2"/>'
                '<node ref="R1" pin="2"/><node ref="R2" pin="1"/></net>'
                '<net name="GND"><node ref="R2" pin="2"/></net>'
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
                        basis="Synthetic parity fixture has no external connector interfaces"
                    ),
                }
            ),
        )
        contract_path = self.island / "tests/contract.json"
        contract = read_model(contract_path, ProjectTestContract)
        mapping = signal_divider_map(tolerance_percents=(1.0, 2.0))
        (divider,) = mapping.dividers
        mapping = mapping.model_copy(
            update={
                "dividers": (
                    divider.model_copy(
                        update={
                            "source_load_limits": SignalDividerSourceLoadLimits(
                                minimum_a=0, maximum_a=0.001, basis="Synthetic source rating"
                            ),
                            "fault_limits": SignalDividerFaultLimits(
                                minimum_input_v=-1,
                                maximum_input_v=25,
                                basis="Synthetic single-fault window",
                            ),
                            "upper_clamp": SignalDividerUpperClamp(
                                minimum_clamp_v=2.5,
                                maximum_injection_a=0.001,
                                basis="Synthetic DC clamp rating",
                            ),
                            "acquisition_budget": SignalDividerAcquisitionBudget(
                                maximum_sampling_capacitance_pf=10,
                                maximum_switch_resistance_ohms=1000,
                                required_time_constants=8,
                                available_acquisition_ns=3000,
                                maximum_input_step_v=3.3,
                                adc_resolution_bits=12,
                                adc_full_scale_v=3.3,
                                basis="Synthetic receiver timing",
                            ),
                            "driving_resistance": SignalDividerDrivingResistance(
                                maximum_ohms=30000, basis="Synthetic receiver driving limit"
                            ),
                            "source_resistance": SignalDividerSourceResistance(
                                minimum_ohms=0,
                                maximum_ohms=1000,
                                basis="Synthetic source impedance",
                            ),
                            "input_current": SignalDividerInputCurrent(
                                minimum_a=0, maximum_a=1e-8, basis="Synthetic receiver leakage"
                            ),
                        }
                    ),
                )
            }
        )
        policy = DesignLintPolicy(signal_divider_map=mapping)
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

            write_netlist(top_value="220k")
            control = await compare("PASS", 0)
            control_coverage = control.signal_divider_coverage
            self.assertEqual(control_coverage.status, "COMPLETE")
            self.assertEqual(control_coverage.netlist_sha256, digest(netlist))
            self.assertEqual(control_coverage.entries[0].status, "COMPLETE")
            self.assertEqual(
                control_coverage.entries[0].maximum_tolerance_percent,
                {"R1": 1.0, "R2": 2.0},
            )
            self.assertIsNotNone(control_coverage.entries[0].calculated_source_current_maximum_a)
            self.assertEqual(len(control_coverage.entries[0].fault_results), 4)
            self.assertIsNotNone(control_coverage.entries[0].calculated_upper_clamp_current_a)
            self.assertIsNotNone(control_coverage.entries[0].acquisition_budget)
            self.assertIsNotNone(control_coverage.entries[0].driving_resistance)
            self.assertIsNotNone(control_coverage.entries[0].source_resistance)
            self.assertIsNotNone(control_coverage.entries[0].calculated_tolerance_input_minimum_v)
            self.assertIsNotNone(control_coverage.entries[0].calculated_loaded_input_minimum_v)

            source_limits = mapping.dividers[0].source_load_limits
            assert source_limits is not None
            source_map = mapping.model_copy(
                update={
                    "dividers": (
                        mapping.dividers[0].model_copy(
                            update={
                                "source_load_limits": source_limits.model_copy(
                                    update={"maximum_a": 1e-5}
                                )
                            }
                        ),
                    )
                }
            )
            write_model(
                contract_path,
                contract.model_copy(
                    update={"design_lint": DesignLintPolicy(signal_divider_map=source_map)}
                ),
            )
            source_fault = await compare("REVIEW", 1)
            self.assertTrue(
                any(
                    "source current is outside" in issue
                    for issue in source_fault.signal_divider_coverage.entries[0].issues
                )
            )
            write_model(contract_path, contract.model_copy(update={"design_lint": policy}))

            limits = mapping.dividers[0].fault_limits
            assert limits is not None
            fault_map = mapping.model_copy(
                update={
                    "dividers": (
                        mapping.dividers[0].model_copy(
                            update={
                                "fault_limits": limits.model_copy(update={"maximum_input_v": 5})
                            }
                        ),
                    )
                }
            )
            write_model(
                contract_path,
                contract.model_copy(
                    update={"design_lint": DesignLintPolicy(signal_divider_map=fault_map)}
                ),
            )
            single_fault = await compare("REVIEW", 1)
            self.assertEqual(single_fault.signal_divider_coverage.entries[0].status, "OUT_OF_RANGE")
            self.assertTrue(
                any(
                    "lower_open" in issue
                    for issue in single_fault.signal_divider_coverage.entries[0].issues
                )
            )
            write_model(contract_path, contract.model_copy(update={"design_lint": policy}))

            clamp = mapping.dividers[0].upper_clamp
            assert clamp is not None
            clamp_fault_map = mapping.model_copy(
                update={
                    "dividers": (
                        mapping.dividers[0].model_copy(
                            update={
                                "upper_clamp": clamp.model_copy(
                                    update={"maximum_injection_a": 1e-5}
                                )
                            }
                        ),
                    )
                }
            )
            write_model(
                contract_path,
                contract.model_copy(
                    update={"design_lint": DesignLintPolicy(signal_divider_map=clamp_fault_map)}
                ),
            )
            clamp_fault = await compare("REVIEW", 1)
            clamp_entry = clamp_fault.signal_divider_coverage.entries[0]
            self.assertEqual(clamp_entry.status, "OUT_OF_RANGE")
            self.assertTrue(
                any("positive-clamp injection exceeds" in issue for issue in clamp_entry.issues)
            )
            write_model(contract_path, contract.model_copy(update={"design_lint": policy}))

            lower_map = mapping.model_copy(
                update={
                    "dividers": (
                        mapping.dividers[0].model_copy(
                            update={
                                "lower_clamp": SignalDividerLowerClamp(
                                    clamp_below_reference_v=0.3,
                                    maximum_injection_a=1e-8,
                                    basis="Synthetic negative clamp",
                                ),
                                "input_current": SignalDividerInputCurrent(
                                    minimum_a=0, maximum_a=0.001, basis="Synthetic sink"
                                ),
                                "minimum_source_voltage_v": 0,
                            }
                        ),
                    )
                }
            )
            write_model(
                contract_path,
                contract.model_copy(
                    update={"design_lint": DesignLintPolicy(signal_divider_map=lower_map)}
                ),
            )
            lower_fault = await compare("REVIEW", 1)
            assert any(
                "negative-clamp injection exceeds" in issue.lower()
                for issue in lower_fault.signal_divider_coverage.entries[0].issues
            )
            write_model(contract_path, contract.model_copy(update={"design_lint": policy}))

            write_netlist(top_value="180k")
            mismatch = await compare("REVIEW", 1)
            entry = mismatch.signal_divider_coverage.entries[0]
            self.assertEqual(entry.status, "OUT_OF_RANGE")
            self.assertEqual(entry.nominal_resistance_ohms["R1"], 180000.0)
            finding = next(
                item for item in mismatch.findings if item.rule_id.endswith("range_mismatch")
            )
            self.assertIn("formula", finding.evidence)


def test_signal_divider_map_cli_mcp_parity() -> None:
    run_mcp_parity(_SignalDividerParityCases, "_case_test_signal_divider_map_parity")
