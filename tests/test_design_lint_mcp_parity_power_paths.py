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


from mcp import Client

from kicad_tooling.hwrepo.contracts import (
    read_model,
    write_model,
)
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    DesignLintReport,
    ProjectTestContract,
    ValidationSummary,
)
from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from tests.mcp_parity_support import run_mcp_parity
from tests.power_parity_scenarios import (
    SyntheticPowerParityHarness,
    _synthetic_power_policy,
    configure_sequence_case,
)
from tests.power_sequence_support import RULE_ID as POWER_SEQUENCE_RULE_ID
from tests.power_sequence_support import power_sequence_map as synthetic_power_sequence_map


class _DesignLintMcpParityPowerPathsCases(SyntheticPowerParityHarness):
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
                    configure_sequence_case(timing_fault, sequence_data, contract_path, contract)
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


def test_power_sequence_map_parity() -> None:
    run_mcp_parity(_DesignLintMcpParityPowerPathsCases, "_case_test_power_sequence_map_parity")
