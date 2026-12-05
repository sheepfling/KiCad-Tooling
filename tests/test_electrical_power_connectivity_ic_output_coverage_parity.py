"""CLI and MCP parity for authored IC power-output source coverage."""

from __future__ import annotations

import asyncio

import pytest

from tests.connector_mapped_interface_support import install_synthetic_connector_interface_map
from tests.electrical_parity_support import (
    ElectricalParityHarness,
    parity_harness,  # noqa: F401
)
from tests.electrical_simulation_support import ISLAND
from tests.power_connectivity_ic_supply_support import (
    ic_power_output_connectivity_requirement,
    ic_supply_netlist,
)

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_cli_and_mcp_match_for_complete_and_omitted_ic_power_output_sources(
    parity: ElectricalParityHarness,
) -> None:
    async def run() -> None:
        parity.configured()
        for root in (parity.root, parity.mcp_root):
            install_synthetic_connector_interface_map(
                root,
                root / ISLAND / "project.json",
                {"J40": ("1",), "J41": ("1",)},
                interface_id="synthetic-ic-power-output-coverage",
                basis="Synthetic connector pinout; connector supplies are outside this case",
                role="other",
            )

        observed = ic_supply_netlist()
        parity.install_netlist_contract(
            observed,
            {"power_connectivity": ic_power_output_connectivity_requirement()},
        )
        complete, _complete_mcp, complete_code = await parity.analyze_electrical(
            "power-connectivity-ic-output-complete"
        )
        assert complete_code == 0
        complete_checks = {item.id: item for item in complete.checks}
        assert (
            complete_checks["power-connectivity/component-power-output-coverage"].status == "PASS"
        )

        parity.install_netlist_contract(
            observed,
            {
                "power_connectivity": ic_power_output_connectivity_requirement(
                    omit_source_pin="U40.2"
                )
            },
        )
        omitted, _omitted_mcp, omitted_code = await parity.analyze_electrical(
            "power-connectivity-ic-output-omitted"
        )
        assert omitted_code == 1
        omitted_checks = {item.id: item for item in omitted.checks}
        coverage = omitted_checks["power-connectivity/component-power-output-coverage"]
        assert coverage.status == "NOT_CONFIGURED"
        assert "U40.2" in coverage.detail

        parity.install_netlist_contract(
            observed,
            {
                "power_connectivity": ic_power_output_connectivity_requirement(
                    omit_source_pin="U40.2",
                    non_source_reasons={
                        "U40.2": "Synthetic monitor output is not a board rail source"
                    },
                )
            },
        )
        dispositioned, _dispositioned_mcp, dispositioned_code = await parity.analyze_electrical(
            "power-connectivity-ic-output-dispositioned"
        )
        assert dispositioned_code == 0
        dispositioned_checks = {item.id: item for item in dispositioned.checks}
        disposition = dispositioned_checks["power-connectivity/component-power-output-coverage"]
        assert disposition.status == "PASS"
        assert "1 explicit non-source dispositions" in disposition.detail

    asyncio.run(run())
