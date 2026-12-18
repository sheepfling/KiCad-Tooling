"""CLI/MCP parity for authored connector contact-current limits."""

from __future__ import annotations

import asyncio

import pytest

from tests.electrical_parity_support import parity_harness  # noqa: F401
from tests.test_connector_contact_group_ratings import group
from tests.test_connector_contact_ratings import contact, netlist, requirement
from tests.test_connector_contact_voltage import _limit
from tests.test_connector_current_allocations import allocation
from tests.test_connector_open_contact_checks import scenario

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


async def _run_connector_contact_rating_parity(parity) -> None:
    parity.configured()
    observed = netlist()
    parity.install_netlist_contract(
        observed,
        {"connector_contact_ratings": requirement()},
    )
    passed, _, pass_returncode = await parity.analyze_electrical("connector-contact-rating-pass")
    assert pass_returncode == 0
    pass_checks = {row.id: row for row in passed.checks}
    check_id = "connector-contact-rating/host-connector/contact-vbus-contact/utilization"
    assert pass_checks[check_id].status == "PASS"

    parity.install_netlist_contract(
        observed,
        {
            "connector_contact_ratings": requirement(
                contacts=(contact(maximum_expected_current_a=1.61),)
            )
        },
    )
    fault, _, fault_returncode = await parity.analyze_electrical("connector-contact-rating-fault")
    assert fault_returncode == 1
    fault_checks = {row.id: row for row in fault.checks}
    assert fault_checks[check_id].status == "FAIL"

    for function, expected in (("GND", "PASS"), ("CHASSIS", "FAIL")):
        item = contact().model_copy(
            update={
                "voltage_limit": _limit().model_copy(
                    update={"expected_reference_function": function}
                )
            }
        )
        parity.install_netlist_contract(
            observed, {"connector_contact_ratings": requirement(contacts=(item,))}
        )
        report, _, code = await parity.analyze_electrical(
            f"connector-voltage-reference-{expected.lower()}"
        )
        assert code == (0 if expected == "PASS" else 1)
        checks = {row.id: row for row in report.checks}
        assert (
            checks["connector-contact-rating/host-connector/contact-vbus-contact/voltage"].status
            == expected
        )

    for current, expected in ((0.8, "PASS"), (0.81, "FAIL")):
        spec = requirement(
            contacts=(
                contact(id="a", maximum_expected_current_a=0.8),
                contact(
                    id="b",
                    pin_number="2",
                    expected_function="GND",
                    expected_net="GND",
                    maximum_expected_current_a=current,
                ),
            )
        )
        entry = spec.requirements[0].model_copy(update={"current_groups": (group(),)})
        parity.install_netlist_contract(
            observed,
            {"connector_contact_ratings": spec.model_copy(update={"requirements": (entry,)})},
        )
        report, _, code = await parity.analyze_electrical(f"connector-group-{expected.lower()}")
        assert code == (0 if expected == "PASS" else 1)
        checks = {row.id: row for row in report.checks}
        assert (
            checks["connector-contact-rating/host-connector/group-bank/utilization"].status
            == expected
        )

    for demand, expected in ((1.6, "PASS"), (1.61, "FAIL")):
        spec = requirement(
            contacts=(
                contact(id="a", maximum_expected_current_a=0.8),
                contact(
                    id="b",
                    pin_number="2",
                    expected_function="GND",
                    expected_net="VBUS",
                    maximum_expected_current_a=0.8,
                ),
            )
        )
        # The second contact's native net must match the explicitly parallel rail.
        parallel_observed = observed.model_copy(update={"nets": {"VBUS": ("J1.1", "J1.2")}})
        limit = group().model_copy(
            update={
                "required_parallel_current_a": demand,
                "parallel_current_basis": "Synthetic parallel rail load",
            }
        )
        entry = spec.requirements[0].model_copy(update={"current_groups": (limit,)})
        parity.install_netlist_contract(
            parallel_observed,
            {"connector_contact_ratings": spec.model_copy(update={"requirements": (entry,)})},
        )
        report, _, code = await parity.analyze_electrical(f"parallel-demand-{expected.lower()}")
        assert code == (0 if expected == "PASS" else 1)
        checks = {row.id: row for row in report.checks}
        assert (
            checks["connector-contact-rating/host-connector/group-bank/parallel-demand"].status
            == expected
        )

    for a, b, expected in ((0.7, 0.7, "PASS"), (0.9, 0.5, "FAIL")):
        limit = group().model_copy(
            update={
                "required_parallel_current_a": 1.4,
                "parallel_current_basis": "Synthetic parallel rail load",
                "parallel_allocation": allocation(a, b),
            }
        )
        entry = entry.model_copy(update={"current_groups": (limit,)})
        parity.install_netlist_contract(
            parallel_observed,
            {"connector_contact_ratings": spec.model_copy(update={"requirements": (entry,)})},
        )
        report, _, code = await parity.analyze_electrical(f"parallel-allocation-{expected.lower()}")
        assert code == (0 if expected == "PASS" else 1)
        checks = {row.id: row for row in report.checks}
        assert (
            checks["connector-contact-rating/host-connector/group-bank/parallel-allocation"].status
            == expected
        )

    for current, expected in ((0.8, "PASS"), (0.81, "FAIL")):
        limit = group().model_copy(
            update={
                "required_parallel_current_a": 1.4,
                "parallel_current_basis": "Synthetic parallel rail load",
                "require_all_single_open_scenarios": True,
                "open_contact_scenarios": (scenario("a", "b", current), scenario("b", "a", 0.8)),
            }
        )
        entry = entry.model_copy(update={"current_groups": (limit,)})
        parity.install_netlist_contract(
            parallel_observed,
            {"connector_contact_ratings": spec.model_copy(update={"requirements": (entry,)})},
        )
        report, _, code = await parity.analyze_electrical(f"open-contact-{expected.lower()}")
        assert code == (0 if expected == "PASS" else 1)
        checks = {row.id: row for row in report.checks}
        assert (
            checks["connector-contact-rating/host-connector/group-bank/open-a"].status == expected
        )
        assert (
            checks["connector-contact-rating/host-connector/group-bank/single-open-coverage"].status
            == "PASS"
        )


def test_connector_contact_rating_requirement_matches_cli_and_mcp(parity) -> None:
    asyncio.run(_run_connector_contact_rating_parity(parity))
