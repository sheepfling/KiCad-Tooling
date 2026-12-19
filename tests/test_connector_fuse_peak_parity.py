"""CLI and MCP agree on connector fuse peak coordination."""

import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from tests.connector_fuse_parity_support import coordinated_netlist_xml
from tests.electrical_parity_support import ElectricalParityHarness, parity_harness
from tests.test_connector_fuse_peak import peak_fixture
from tests.test_connector_fuse_withstand import coordinated_contacts

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_connector_fuse_peak_parity(parity: ElectricalParityHarness) -> None:
    assert callable(parity_harness)

    async def run() -> None:
        parity.configured()
        for limit, expected in ((100, "PASS"), (99, "FAIL")):
            contact, fuse = peak_fixture(limit)
            spec, _ = coordinated_contacts()
            with TemporaryDirectory() as directory:
                path = Path(directory) / "synthetic.xml"
                path.write_text(coordinated_netlist_xml())
                observed = read_netlist(path)
            requirement = spec.requirements[0]
            item = requirement.contacts[0].model_copy(update={"fuse_withstand": contact})
            spec = spec.model_copy(
                update={"requirements": (requirement.model_copy(update={"contacts": (item,)}),)}
            )
            parity.install_netlist_contract(
                observed, {"connector_contact_ratings": spec, "component_power_ratings": fuse}
            )
            report, _, _ = await parity.analyze_electrical(
                f"connector-fuse-peak-{expected.lower()}"
            )
            assert next(c for c in report.checks if c.id.endswith("/fuse-peak")).status == expected

    asyncio.run(run())
