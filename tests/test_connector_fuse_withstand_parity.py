"""Connector fuse coordination agrees across electrical surfaces."""

import asyncio

import pytest

from tests.connector_fuse_parity_support import coordinated_netlist_xml
from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_connector_contact_ratings import contact, requirement
from tests.test_connector_fuse_withstand import timed_fuse_requirements, withstand

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_fuse_withstand_matches_cli_and_mcp(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from kicad_tooling.hwrepo.native_report_parsing import read_netlist

        with TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic.xml"
            path.write_text(coordinated_netlist_xml())
            observed = read_netlist(path)
        for bound, expected in ((20, "PASS"), (19, "FAIL")):
            item = contact(expected_net="FUSED").model_copy(
                update={
                    "fuse_withstand": withstand().model_copy(
                        update={"minimum_contact_withstand_a2s": bound}
                    )
                }
            )
            parity.install_netlist_contract(
                observed,
                {
                    "connector_contact_ratings": requirement(contacts=(item,)),
                    "component_power_ratings": timed_fuse_requirements(),
                },
            )
            report, _, code = await parity.analyze_electrical(f"fuse-contact-{expected.lower()}")
            assert code == (0 if expected == "PASS" else 1)
            assert (
                next(c for c in report.checks if c.id.endswith("/fuse-withstand")).status
                == expected
            )

    asyncio.run(run())
