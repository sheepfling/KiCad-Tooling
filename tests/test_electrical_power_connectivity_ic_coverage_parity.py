"""CLI and MCP parity for authored IC supply endpoint coverage."""

from __future__ import annotations

import asyncio

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import DesignLintPolicy, ProjectTestContract
from tests.connector_mapped_interface_support import install_synthetic_connector_interface_map
from tests.electrical_parity_support import (
    ElectricalParityHarness,
    parity_harness,  # noqa: F401
)
from tests.electrical_simulation_support import ISLAND
from tests.power_connectivity_ic_supply_support import (
    ic_supply_connectivity_requirement,
    ic_supply_netlist,
    ic_supply_range_map,
)

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_cli_and_mcp_match_for_complete_and_omitted_ic_supply_endpoints(
    parity: ElectricalParityHarness,
) -> None:
    async def run() -> None:
        parity.configured()
        for root in (parity.root, parity.mcp_root):
            manifest_path = root / ISLAND / "project.json"
            install_synthetic_connector_interface_map(
                root,
                manifest_path,
                {"J40": ("1",), "J41": ("1",)},
                interface_id="synthetic-ic-supply-endpoints",
                basis="Synthetic connector pinout; supplies are not compared by this test",
                role="other",
            )
            project_checks_path = root / ISLAND / "tests/contract.json"
            project_checks = read_model(project_checks_path, ProjectTestContract)
            policy = project_checks.design_lint or DesignLintPolicy()
            write_model(
                project_checks_path,
                project_checks.model_copy(
                    update={
                        "design_lint": policy.model_copy(
                            update={"component_supply_voltage_range_map": ic_supply_range_map()}
                        )
                    }
                ),
            )

        observed = ic_supply_netlist()
        parity.install_netlist_contract(
            observed,
            {"power_connectivity": ic_supply_connectivity_requirement()},
        )
        complete, _complete_mcp, complete_code = await parity.analyze_electrical(
            "power-connectivity-ic-supply-complete"
        )
        assert complete_code == 0
        complete_checks = {item.id: item for item in complete.checks}
        assert complete_checks["power-connectivity/component-supply-coverage"].status == "PASS"

        parity.install_netlist_contract(
            observed,
            {"power_connectivity": ic_supply_connectivity_requirement(omit_component="U41")},
        )
        omitted, _omitted_mcp, omitted_code = await parity.analyze_electrical(
            "power-connectivity-ic-supply-omitted"
        )
        assert omitted_code == 1
        omitted_checks = {item.id: item for item in omitted.checks}
        coverage = omitted_checks["power-connectivity/component-supply-coverage"]
        assert coverage.status == "NOT_CONFIGURED"
        assert "U41.1" in coverage.detail

    asyncio.run(run())
