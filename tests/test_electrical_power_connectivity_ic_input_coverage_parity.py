"""CLI/MCP parity for source-bound IC power-input endpoint coverage."""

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
    ic_power_input_connectivity_requirement,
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


def test_cli_and_mcp_match_for_complete_omitted_and_open_ic_power_inputs(
    parity: ElectricalParityHarness,
) -> None:
    async def run() -> None:
        parity.configured()
        for root in (parity.root, parity.mcp_root):
            install_synthetic_connector_interface_map(
                root,
                root / ISLAND / "project.json",
                {"J40": ("1",), "J41": ("1",)},
                interface_id="synthetic-ic-power-input-coverage",
                basis="Synthetic connector pinout; connector supplies are outside this case",
                role="supply",
            )

        observed = ic_supply_netlist()
        parity.install_netlist_contract(
            observed,
            {"power_connectivity": ic_power_input_connectivity_requirement()},
        )
        complete, _complete_mcp, complete_code = await parity.analyze_electrical(
            "power-connectivity-ic-input-complete"
        )
        assert complete_code == 0
        complete_checks = {item.id: item for item in complete.checks}
        assert complete_checks["power-connectivity/component-power-input-coverage"].status == "PASS"

        parity.install_netlist_contract(
            observed,
            {"power_connectivity": ic_power_input_connectivity_requirement(omit_input_pin="U41.1")},
        )
        omitted, _omitted_mcp, omitted_code = await parity.analyze_electrical(
            "power-connectivity-ic-input-omitted"
        )
        assert omitted_code == 1
        omitted_checks = {item.id: item for item in omitted.checks}
        omitted_coverage = omitted_checks["power-connectivity/component-power-input-coverage"]
        assert omitted_coverage.status == "NOT_CONFIGURED"
        assert "U41.1" in omitted_coverage.detail

        open_netlist = observed.model_copy(
            update={
                "nets": {
                    net: tuple(pin for pin in pins if pin != "U41.1")
                    for net, pins in observed.nets.items()
                    if tuple(pin for pin in pins if pin != "U41.1")
                }
            }
        )
        parity.install_netlist_contract(
            open_netlist,
            {
                "power_connectivity": ic_power_input_connectivity_requirement(
                    omit_input_pin="U41.1",
                    unconnected_reasons={"U41.1": "Synthetic unused input option"},
                )
            },
        )
        dispositioned, _dispositioned_mcp, dispositioned_code = await parity.analyze_electrical(
            "power-connectivity-ic-input-open-disposition"
        )
        assert dispositioned_code == 0
        dispositioned_checks = {item.id: item for item in dispositioned.checks}
        disposition = dispositioned_checks["power-connectivity/component-power-input-coverage"]
        assert disposition.status == "PASS"
        assert "1 explicit open-pin reasons" in disposition.detail

    asyncio.run(run())
