"""Explicit power group membership protects against removed participants."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_coverage import evaluate, source_matched_connector_pin_evidence
from kicad_tooling.hwrepo.models import ConnectorInterfaceReview
from tests.design_lint_fixtures.connector_coverage import (
    inventory_review,
    uart_header_interface,
    uart_peer_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("members", (("J1",), ("J1", "j1"), ("J2", "J3")))
def test_invalid_group_members(members: tuple[str, ...]) -> None:
    with pytest.raises(ValidationError):
        ConnectorInterfaceReview(
            reference="J1",
            disposition="interface",
            basis="Synthetic",
            interface_id="first",
            pin_map={"3": "3"},
            require_group_common_power_domains=True,
            power_domain_comparison_group="group",
            power_domain_comparison_basis="Synthetic",
            power_domain_group_members=members,
        )


@pytest.mark.parametrize("case", ("complete", "removed", "inconsistent", "undeclared"))
def test_group_membership(case: str) -> None:
    interfaces = {name: uart_header_interface(name) for name in ("first", "second")}
    reviews = tuple(
        ConnectorInterfaceReview(
            reference=reference,
            disposition="interface",
            basis="Synthetic",
            interface_id=name,
            pin_map={"1": "1", "2": "2", "3": "3"},
            require_group_common_power_domains=True,
            power_domain_comparison_group="group",
            power_domain_comparison_basis="Synthetic",
            power_domain_group_members=(
                ()
                if case == "undeclared"
                else ("J1", "J2", "J3")
                if case == "removed" or (case == "inconsistent" and reference == "J1")
                else ("J1", "J2")
            ),
        )
        for reference, name in (("J1", "first"), ("J2", "second"))
    )
    observed = uart_peer_netlist()
    report = evaluate(
        observed,
        tuple(interfaces),
        reviews,
        interfaces,
        interface_catalog_sha256="a" * 64,
        inventory_review=inventory_review(),
    )
    assert (report.status == "COMPLETE") == (case in {"complete", "undeclared"})
    if case in {"removed", "inconsistent"}:
        assert all(
            any("members" in issue or "member declarations" in issue for issue in e.issues)
            for e in report.entries
        )
        assert not source_matched_connector_pin_evidence(observed, report)


def test_replay_rejects_changed_group_roster() -> None:
    interfaces = {name: uart_header_interface(name) for name in ("first", "second")}
    reviews = tuple(
        ConnectorInterfaceReview(
            reference=reference,
            disposition="interface",
            basis="Synthetic",
            interface_id=name,
            pin_map={"1": "1", "2": "2", "3": "3"},
            require_group_common_power_domains=True,
            power_domain_comparison_group="group",
            power_domain_comparison_basis="Synthetic",
            power_domain_group_members=("J1", "J2"),
        )
        for reference, name in (("J1", "first"), ("J2", "second"))
    )
    observed = uart_peer_netlist()
    report = evaluate(
        observed,
        tuple(interfaces),
        reviews,
        interfaces,
        interface_catalog_sha256="a" * 64,
        inventory_review=inventory_review(),
    )
    assert source_matched_connector_pin_evidence(observed, report)
    entries = tuple(
        entry.model_copy(update={"power_domain_group_members": ("J1", "J2", "J3")})
        for entry in report.entries
    )
    changed = report.model_copy(update={"entries": entries})
    assert not source_matched_connector_pin_evidence(observed, changed)
