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
from kicad_tooling.hwrepo.crystal_drive_level import CrystalDriveLevel
from kicad_tooling.hwrepo.crystal_startup_margin import CrystalStartupMargin
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    DesignLintPolicy,
    DesignLintReport,
    ProjectManifest,
    ProjectTestContract,
    ValidationSummary,
)
from tests.mcp_parity_support import (
    McpParityHarness,
    run_mcp_parity,
)
from tests.test_crystal_networks import crystal_map as synthetic_crystal_network_map


class _DesignLintMcpParityCrystalCases(McpParityHarness):
    async def _case_test_crystal_network_map_parity(self) -> None:
        """Compare source-bound crystal topology and load evidence through CLI and MCP."""
        manifest_path = self.island / "project.json"
        manifest = read_model(manifest_path, ProjectManifest)
        write_model(manifest_path, manifest.model_copy(update={"toolchain_id": "kicad-10.0.5"}))
        native = self.native_evidence()
        netlist = native.parent / "netlist.xml"
        netlist.write_text(
            "<export><components>"
            '<comp ref="U1"><value>Synthetic MCU</value>'
            '<fields><field name="PART_ID">SYNTHETIC-U1</field></fields>'
            "<footprint>Synthetic:SOIC-8</footprint>"
            '<libsource lib="Synthetic" part="Oscillator"/></comp>'
            '<comp ref="Y1"><value>Synthetic 16 MHz crystal</value>'
            '<fields><field name="PART_ID">SYNTHETIC-Y1</field></fields>'
            "<footprint>Synthetic:Crystal-3225</footprint>"
            '<libsource lib="Device" part="Crystal"/></comp>'
            '<comp ref="C1"><value>18pF</value><footprint>Synthetic:0603</footprint>'
            '<fields><field name="PART_ID">SYNTHETIC-C1</field></fields>'
            '<libsource lib="Device" part="C"/></comp>'
            '<comp ref="C2"><value>18pF</value><footprint>Synthetic:0603</footprint>'
            '<fields><field name="PART_ID">SYNTHETIC-C2</field></fields>'
            '<libsource lib="Device" part="C"/></comp>'
            "</components><libparts>"
            '<libpart lib="Synthetic" part="Oscillator"><pins>'
            '<pin num="1" name="XTAL_IN" type="input"/>'
            '<pin num="2" name="XTAL_OUT" type="output"/>'
            "</pins></libpart>"
            '<libpart lib="Device" part="Crystal"><pins>'
            '<pin num="1" name="1" type="passive"/>'
            '<pin num="2" name="2" type="passive"/>'
            "</pins></libpart>"
            '<libpart lib="Device" part="C"><pins>'
            '<pin num="1" name="1" type="passive"/>'
            '<pin num="2" name="2" type="passive"/>'
            "</pins></libpart></libparts><nets>"
            '<net name="OSC_IN"><node ref="U1" pin="1"/>'
            '<node ref="Y1" pin="1"/><node ref="C1" pin="1"/></net>'
            '<net name="OSC_OUT"><node ref="U1" pin="2"/>'
            '<node ref="Y1" pin="2"/><node ref="C2" pin="1"/></net>'
            '<net name="GND"><node ref="C1" pin="2"/><node ref="C2" pin="2"/></net>'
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
        mapping = synthetic_crystal_network_map()
        (network,) = mapping.networks
        caps = tuple(
            cap.model_copy(
                update={
                    "tolerance_percent": 1.0,
                    "tolerance_basis": "Synthetic capacitor limits",
                    "oscillator_node": node,
                    "expected_part_id": f"SYNTHETIC-{cap.reference}",
                }
            )
            for cap, node in zip(network.load_capacitors, ("input", "output"), strict=True)
        )
        mapping = mapping.model_copy(
            update={
                "networks": (
                    network.model_copy(
                        update={
                            "load_capacitors": caps,
                            "drive_level": CrystalDriveLevel(
                                maximum_motional_current_rms_a=0.001,
                                maximum_crystal_esr_ohms=50,
                                allowable_drive_w=0.0001,
                                maximum_utilization_fraction=1,
                                conditions="Synthetic operating range",
                                basis="Synthetic characterization",
                            ),
                            "startup_margin": CrystalStartupMargin(
                                minimum_negative_resistance_magnitude_ohms=500,
                                maximum_crystal_esr_ohms=100,
                                minimum_margin_ratio=5,
                                conditions="Synthetic operating range",
                                basis="Synthetic characterization",
                            ),
                            "expected_oscillator_part_id": "SYNTHETIC-U1",
                            "expected_resonator_part_id": "SYNTHETIC-Y1",
                            "expected_oscillator_input_function": "XTAL_IN",
                            "expected_oscillator_output_function": "XTAL_OUT",
                            "minimum_target_load_pf": 9,
                            "maximum_target_load_pf": 13,
                        }
                    ),
                )
            }
        )
        write_model(
            contract_path,
            contract.model_copy(
                update={"design_lint": DesignLintPolicy(crystal_network_map=mapping)}
            ),
        )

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

            matched = await compare("PASS", 0)
            self.assertEqual(matched.crystal_network_coverage.status, "COMPLETE")
            self.assertEqual(matched.crystal_network_coverage.netlist_sha256, digest(netlist))
            entry = matched.crystal_network_coverage.entries[0]
            self.assertEqual(entry.status, "COMPLETE")
            self.assertEqual(entry.calculated_drive_power_w, 0.00005)
            drive = mapping.networks[0].drive_level
            assert drive is not None
            drive_map = mapping.model_copy(
                update={
                    "networks": (
                        mapping.networks[0].model_copy(
                            update={
                                "drive_level": drive.model_copy(
                                    update={"allowable_drive_w": 0.00001}
                                )
                            }
                        ),
                    )
                }
            )
            write_model(
                contract_path,
                contract.model_copy(
                    update={"design_lint": DesignLintPolicy(crystal_network_map=drive_map)}
                ),
            )
            drive_fault = await compare("REVIEW", 1)
            self.assertEqual(drive_fault.crystal_network_coverage.entries[0].status, "OUT_OF_RANGE")
            write_model(
                contract_path,
                contract.model_copy(
                    update={"design_lint": DesignLintPolicy(crystal_network_map=mapping)}
                ),
            )
            self.assertEqual(entry.calculated_startup_margin_ratio, 5)
            margin = mapping.networks[0].startup_margin
            assert margin is not None
            fault_map = mapping.model_copy(
                update={
                    "networks": (
                        mapping.networks[0].model_copy(
                            update={
                                "startup_margin": margin.model_copy(
                                    update={"minimum_margin_ratio": 6}
                                )
                            }
                        ),
                    )
                }
            )
            write_model(
                contract_path,
                contract.model_copy(
                    update={"design_lint": DesignLintPolicy(crystal_network_map=fault_map)}
                ),
            )
            startup_fault = await compare("REVIEW", 1)
            self.assertEqual(
                startup_fault.crystal_network_coverage.entries[0].status, "OUT_OF_RANGE"
            )
            write_model(
                contract_path,
                contract.model_copy(
                    update={"design_lint": DesignLintPolicy(crystal_network_map=mapping)}
                ),
            )
            self.assertEqual(entry.calculated_minimum_load_pf, 9.91)
            self.assertEqual(entry.calculated_maximum_load_pf, 12.09)
            self.assertEqual(entry.capacitor_tolerance_percent, {"C1": 1.0, "C2": 1.0})

            netlist.write_text(
                netlist.read_text(encoding="utf-8").replace(
                    '<net name="OSC_IN"><node ref="U1" pin="1"/>'
                    '<node ref="Y1" pin="1"/><node ref="C1" pin="1"/>'
                    '</net><net name="OSC_OUT"><node ref="U1" pin="2"/>'
                    '<node ref="Y1" pin="2"/><node ref="C2" pin="1"/></net>',
                    '<net name="OSC_IN"><node ref="U1" pin="1"/>'
                    '<node ref="Y1" pin="1"/><node ref="C1" pin="1"/>'
                    '<node ref="C2" pin="1"/></net>'
                    '<net name="OSC_OUT"><node ref="U1" pin="2"/>'
                    '<node ref="Y1" pin="2"/></net>',
                ),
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
            mismatched = await compare("REVIEW", 1)
            self.assertEqual(mismatched.crystal_network_coverage.entries[0].status, "INCOMPLETE")
            self.assertTrue(
                any(
                    finding.rule_id == "oscillator.crystal_load_network_mismatch"
                    for finding in mismatched.findings
                )
            )


def test_crystal_network_map_parity() -> None:
    run_mcp_parity(_DesignLintMcpParityCrystalCases, "_case_test_crystal_network_map_parity")
