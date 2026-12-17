"""Synthetic regressions for project-scoped connector return-contact review."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_peer_pin_models import ConnectorPinRole
from kicad_tooling.hwrepo.connector_return_distribution_models import (
    ConnectorReturnDistributionMap,
    ConnectorReturnDistributionRequirement,
)
from kicad_tooling.hwrepo.design_lint import candidates, text_report
from kicad_tooling.hwrepo.models import (
    ContractCoachReport,
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
    NetlistContract,
)
from tests.design_lint_fixtures.connector_return_distribution import (
    connector_coverage,
    distribution_map,
    observed_link,
)
from tests.design_lint_fixtures.isolated_review_policy import evaluate_isolated as evaluate

pytestmark = [
    pytest.mark.connector_lint,
    pytest.mark.design_lint,
    pytest.mark.return_path_lint,
]


def lint_report(
    roles: tuple[ConnectorPinRole | None, ...],
    *,
    policy: DesignLintPolicy | None = None,
    omit_interface_pin: str | None = None,
    shared_returns: bool = False,
    observed_override: NetlistContract | None = None,
):
    observed = (
        observed_override
        if observed_override is not None
        else observed_link(roles, shared_returns=shared_returns)
    )
    coverage = connector_coverage(
        roles,
        observed=observed,
        omit_interface_pin=omit_interface_pin,
    )
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-return-distribution",
        observed=observed,
        netlist_sha256="e" * 64,
    )
    return evaluate(
        "synthetic-return-distribution",
        coach,
        policy or DesignLintPolicy(),
        connector_coverage=coverage,
    )


def test_ratio_adds_a_distinct_finding_with_explicit_pin_evidence() -> None:
    roles = ("signal",) * 6 + ("return", "supply", "shield")
    observed = observed_link(roles)
    coverage = connector_coverage(roles)
    baseline = candidates(observed)
    assert not (
        {
            "connector.repeated_pin_function",
            "connector.no_connected_return",
            "connector.unconnected_return_pin",
        }
        & {item.rule_id for item in baseline}
    )

    result = lint_report(
        roles,
        policy=DesignLintPolicy(connector_return_distribution_map=distribution_map()),
    )
    assert coverage.status == "COMPLETE"
    assert result.status == "REVIEW"
    assert {item.rule_id for item in result.findings} == {"connector.return_distribution"}
    finding = result.findings[0]
    assert finding.evidence["signal_contact_count"] == ("6",)
    assert finding.evidence["return_contact_count"] == ("1",)
    assert "interface 7 -> J1.7" in finding.evidence["return_pins"]
    assert "interface 8 -> J1.8" in finding.evidence["supply_pins_excluded"]
    assert "interface 9 -> J1.9" in finding.evidence["shield_pins_excluded"]
    assert "Connector return-distribution coverage: COMPLETE" in text_report(result)
    assert "this ratio does not require returns to share a net" in finding.message


def test_mapping_order_preserves_findings_and_ratio_threshold_is_causal() -> None:
    roles = ("signal",) * 8 + ("return", "return", "supply", "shield")
    policy = DesignLintPolicy(connector_return_distribution_map=distribution_map())
    boundary_roles = ("signal",) * 6 + ("return", "return")
    boundary_report = lint_report(
        boundary_roles,
        policy=policy,
        shared_returns=True,
    )
    assert boundary_report.connector_return_distribution.status == "COMPLETE"
    assert boundary_report.connector_return_distribution.entries[0].signal_to_return_ratio == 3.0
    assert "connector.return_distribution" not in {
        finding.rule_id for finding in boundary_report.findings
    }

    observed = observed_link(roles, shared_returns=True)
    reordered = observed.model_copy(
        update={
            "nets": dict(reversed(tuple(observed.nets.items()))),
            "component_pin_numbers": {
                reference: tuple(reversed(numbers))
                for reference, numbers in observed.component_pin_numbers.items()
            },
            "pin_functions": dict(reversed(tuple(observed.pin_functions.items()))),
        }
    )

    original = lint_report(roles, policy=policy, observed_override=observed)
    permuted = lint_report(roles, policy=policy, observed_override=reordered)
    assert original.status == "REVIEW"
    assert permuted.status == original.status
    assert "connector.return_distribution" in {finding.rule_id for finding in original.findings}
    assert tuple(
        (finding.rule_id, finding.fingerprint, finding.message, finding.evidence)
        for finding in original.findings
    ) == tuple(
        (finding.rule_id, finding.fingerprint, finding.message, finding.evidence)
        for finding in permuted.findings
    )

    original_entry = original.connector_return_distribution.entries[0]
    permuted_entry = permuted.connector_return_distribution.entries[0]
    assert original_entry.signal_pin_count == 8
    assert original_entry.return_pin_count == 2
    assert original_entry.signal_to_return_ratio == 4.0
    assert (
        permuted_entry.signal_pin_count,
        permuted_entry.return_pin_count,
        permuted_entry.signal_to_return_ratio,
    ) == (
        original_entry.signal_pin_count,
        original_entry.return_pin_count,
        original_entry.signal_to_return_ratio,
    )


def test_exact_boundary_passes_and_net_grouping_does_not_change_the_ratio() -> None:
    roles = ("signal",) * 6 + ("return", "return", "supply", "shield")
    policy = DesignLintPolicy(connector_return_distribution_map=distribution_map())
    shared = lint_report(roles, policy=policy, shared_returns=True)
    assert shared.status == "PASS"
    assert shared.connector_return_distribution.status == "COMPLETE"
    entry = shared.connector_return_distribution.entries[0]
    assert entry.signal_pin_count == 6
    assert entry.return_pin_count == 2
    assert entry.signal_to_return_ratio == 3.0
    assert entry.required_return_pin_count == 2
    assert entry.supply_pin_map == {"9": "J1.9"}
    assert entry.shield_pin_map == {"10": "J1.10"}

    split = lint_report(roles, policy=policy)
    assert split.connector_return_distribution.entries[0].status == "COMPLETE"
    assert split.connector_return_distribution.entries[0].signal_to_return_ratio == 3.0
    assert split.status == "REVIEW"
    assert "connector.repeated_pin_function" in {item.rule_id for item in split.findings}
    assert "connector.return_distribution" not in {item.rule_id for item in split.findings}
    assert (
        split.connector_return_distribution.entries[0].signal_to_return_ratio
        == shared.connector_return_distribution.entries[0].signal_to_return_ratio
    )


def test_below_scope_power_connector_does_not_trigger_the_signal_ratio() -> None:
    roles = ("supply", "shield")
    result = lint_report(
        roles,
        policy=DesignLintPolicy(
            connector_return_distribution_map=distribution_map(minimum_signal_pin_count=4)
        ),
    )
    assert result.status == "PASS"
    assert result.connector_return_distribution.entries[0].status == "BELOW_SCOPE"
    assert not (any(item.rule_id == "connector.return_distribution" for item in result.findings))


def test_missing_role_or_incomplete_pin_mapping_keeps_coverage_at_review() -> None:
    roles: tuple[ConnectorPinRole | None, ...] = ("signal",) * 5 + (
        "return",
        None,
        "shield",
    )
    missing_role = lint_report(
        roles,
        policy=DesignLintPolicy(connector_return_distribution_map=distribution_map()),
    )
    assert missing_role.status == "REVIEW"
    assert missing_role.connector_return_distribution.status == "INCOMPLETE"
    entry = missing_role.connector_return_distribution.entries[0]
    assert entry.unclassified_pin_map == {"7": "J1.7"}
    assert any(item.rule_id == "connector.return_distribution" for item in missing_role.findings)

    incomplete_map = lint_report(
        ("signal",) * 5 + ("return", "supply", "shield"),
        policy=DesignLintPolicy(connector_return_distribution_map=distribution_map()),
        omit_interface_pin="8",
    )
    assert incomplete_map.connector_return_distribution.status == "INCOMPLETE"
    assert incomplete_map.connector_return_distribution.entries[0].status == "INCOMPLETE"
    assert incomplete_map.status == "REVIEW"


def test_project_policy_can_review_block_disable_or_exactly_ignore() -> None:
    roles = ("signal",) * 6 + ("return", "supply", "shield")
    fault_map = distribution_map()
    reviewed = lint_report(
        roles,
        policy=DesignLintPolicy(connector_return_distribution_map=fault_map),
    )
    candidate = reviewed.findings[0]
    blocked = lint_report(
        roles,
        policy=DesignLintPolicy(
            connector_return_distribution_map=fault_map,
            rules=(
                DesignLintRuleOverride(
                    rule_id="connector.return_distribution",
                    mode="block",
                    reason="Synthetic authored return-contact requirement",
                ),
            ),
        ),
    )
    assert blocked.status == "FAIL"

    disabled = lint_report(
        roles,
        policy=DesignLintPolicy(
            connector_return_distribution_map=fault_map,
            rules=(
                DesignLintRuleOverride(
                    rule_id="connector.return_distribution",
                    mode="off",
                    reason="Synthetic interface is reviewed under another owner process",
                ),
            ),
        ),
    )
    assert disabled.status == "PASS"
    assert disabled.findings[0].disposition == "RULE_OFF"

    ignored = lint_report(
        roles,
        policy=DesignLintPolicy(
            connector_return_distribution_map=fault_map,
            ignores=(
                DesignLintIgnore(
                    rule_id=candidate.rule_id,
                    fingerprint=candidate.fingerprint,
                    reason="Synthetic ratio reviewed and accepted",
                ),
            ),
        ),
    )
    assert ignored.status == "PASS"
    assert ignored.findings[0].disposition == "IGNORED"


def test_no_threshold_is_not_requested() -> None:
    result = lint_report(("signal",) * 6 + ("return",))
    assert result.status == "PASS"
    assert result.connector_return_distribution.status == "NOT_REQUESTED"
    assert not (any(item.rule_id == "connector.return_distribution" for item in result.findings))


def test_return_distribution_map_rejects_duplicate_ids_and_interfaces() -> None:
    first = distribution_map().requirements[0]
    with pytest.raises(ValidationError, match="IDs must be unique"):
        ConnectorReturnDistributionMap(requirements=(first, first))
    duplicate_interface = first.model_copy(update={"id": "second"})
    with pytest.raises(ValidationError, match="interfaces must be unique"):
        ConnectorReturnDistributionMap(requirements=(first, duplicate_interface))


def test_rounded_display_ratio_cannot_override_required_return_count() -> None:
    roles = ("signal", "return", "return", "return")
    policy = DesignLintPolicy(
        connector_return_distribution_map=distribution_map(
            minimum_signal_pin_count=1, maximum_signal_to_return_ratio=0.3333333333333333
        )
    )
    report = lint_report(roles, policy=policy)
    (entry,) = report.connector_return_distribution.entries
    assert entry.signal_to_return_ratio == entry.maximum_signal_to_return_ratio
    assert entry.required_return_pin_count == 4
    assert entry.status == "OUT_OF_RANGE"
    finding = next(f for f in report.findings if f.rule_id == "connector.return_distribution")
    assert finding.evidence["maximum_signal_to_return_ratio"] == ("0.3333333333333333",)
    assert finding.evidence["required_return_contact_count"] == ("4",)


def test_next_decimal_ratio_allows_three_returns() -> None:
    roles = ("signal", "return", "return", "return")
    policy = DesignLintPolicy(
        connector_return_distribution_map=distribution_map(
            minimum_signal_pin_count=1, maximum_signal_to_return_ratio=0.3333333333333334
        )
    )
    (entry,) = lint_report(roles, policy=policy).connector_return_distribution.entries
    assert entry.required_return_pin_count == 3
    assert entry.status == "COMPLETE"


def test_tiny_ratio_keeps_exact_required_count() -> None:
    roles = ("signal", "return")
    policy = DesignLintPolicy(
        connector_return_distribution_map=distribution_map(
            minimum_signal_pin_count=1, maximum_signal_to_return_ratio=3e-100
        )
    )
    (entry,) = lint_report(roles, policy=policy).connector_return_distribution.entries
    assert entry.required_return_pin_count == (10**100 + 2) // 3
    assert entry.status == "OUT_OF_RANGE"


@pytest.mark.parametrize("open_return", (False, True), ids=("connected", "open"))
def test_authored_connected_return_minimum(open_return: bool) -> None:
    roles = ("signal", "return", "return", "shield")
    mapping = distribution_map(minimum_signal_pin_count=1)
    requirement = mapping.requirements[0].model_copy(update={"minimum_connected_return_pins": 2})
    mapping = mapping.model_copy(update={"requirements": (requirement,)})
    observed = observed_link(roles)
    if open_return:
        observed = observed.model_copy(
            update={
                "nets": {net: pins for net, pins in observed.nets.items() if "J1.3" not in pins}
            }
        )
    report = lint_report(
        roles,
        policy=DesignLintPolicy(connector_return_distribution_map=mapping),
        observed_override=observed,
    )
    (entry,) = report.connector_return_distribution.entries
    assert entry.return_pin_count == 2
    assert entry.connected_return_pins == (("J1.2",) if open_return else ("J1.2", "J1.3"))
    assert entry.status == ("OUT_OF_RANGE" if open_return else "COMPLETE")
    findings = tuple(f for f in report.findings if f.rule_id == "connector.return_distribution")
    assert len(findings) == int(open_return)
    if open_return:
        assert findings[0].evidence["minimum_connected_return_pins"] == ("2",)
        assert findings[0].evidence["connected_return_pins"] == ("J1.2",)


def test_ambiguous_return_assignment_does_not_count_as_connected() -> None:
    roles = ("signal", "return")
    mapping = distribution_map(minimum_signal_pin_count=1)
    requirement = mapping.requirements[0].model_copy(update={"minimum_connected_return_pins": 1})
    mapping = mapping.model_copy(update={"requirements": (requirement,)})
    observed = observed_link(roles)
    observed = observed.model_copy(update={"nets": {**observed.nets, "SECOND": ("J1.2",)}})
    (entry,) = lint_report(
        roles,
        policy=DesignLintPolicy(connector_return_distribution_map=mapping),
        observed_override=observed,
    ).connector_return_distribution.entries
    assert entry.connected_return_pins == ()
    assert entry.status == "INCOMPLETE"
    assert entry.issues


@pytest.mark.parametrize("allowed", ("NET_02", "OTHER_RETURN"))
def test_connected_return_must_match_authored_net(allowed: str) -> None:
    roles = ("signal", "return")
    mapping = distribution_map(minimum_signal_pin_count=1)
    requirement = mapping.requirements[0].model_copy(
        update={
            "minimum_connected_return_pins": 1,
            "allowed_return_nets": (allowed,),
        }
    )
    mapping = mapping.model_copy(update={"requirements": (requirement,)})
    report = lint_report(roles, policy=DesignLintPolicy(connector_return_distribution_map=mapping))
    (entry,) = report.connector_return_distribution.entries
    assert entry.connected_return_pins == ("J1.2",)
    assert entry.matching_return_pins == (("J1.2",) if allowed == "NET_02" else ())
    assert entry.status == ("COMPLETE" if allowed == "NET_02" else "OUT_OF_RANGE")
    if allowed != "NET_02":
        finding = next(f for f in report.findings if f.rule_id == "connector.return_distribution")
        assert finding.evidence["allowed_return_nets"] == (allowed,)
        assert finding.evidence["matching_return_pins"] == ()


@pytest.mark.parametrize(
    ("minimum", "nets"),
    ((None, ("GND",)), (0, ("GND",)), (1, ("GND", "GND"))),
)
def test_allowed_return_nets_require_unique_names_and_positive_minimum(minimum, nets) -> None:
    from kicad_tooling.hwrepo.connector_return_distribution_models import (
        ConnectorReturnDistributionRequirement,
    )

    with pytest.raises(ValidationError):
        ConnectorReturnDistributionRequirement(
            id="link",
            interface_id="link",
            minimum_signal_pin_count=1,
            maximum_signal_to_return_ratio=2,
            minimum_connected_return_pins=minimum,
            allowed_return_nets=nets,
            basis="Synthetic reviewed allocation",
        )


@pytest.mark.parametrize("shared", (False, True), ids=("split", "shared"))
def test_common_return_minimum_is_per_net(shared: bool) -> None:
    roles = ("signal", "return", "return")
    mapping = distribution_map(minimum_signal_pin_count=1)
    requirement = mapping.requirements[0].model_copy(
        update={
            "minimum_connected_return_pins": 2,
            "require_common_return_net": True,
        }
    )
    mapping = mapping.model_copy(update={"requirements": (requirement,)})
    report = lint_report(
        roles,
        policy=DesignLintPolicy(connector_return_distribution_map=mapping),
        shared_returns=shared,
    )
    (entry,) = report.connector_return_distribution.entries
    assert entry.status == ("COMPLETE" if shared else "OUT_OF_RANGE")
    assert len(entry.return_net_memberships) == (1 if shared else 2)
    if not shared:
        finding = next(f for f in report.findings if f.rule_id == "connector.return_distribution")
        assert finding.evidence["require_common_return_net"] == ("true",)


@pytest.mark.parametrize("common", (False, True))
def test_shared_return_requires_common_review(common: bool) -> None:
    values = {
        "id": "synthetic",
        "interface_id": "synthetic-link",
        "minimum_signal_pin_count": 1,
        "maximum_signal_to_return_ratio": 2.0,
        "minimum_connected_return_pins": 1,
        "require_common_return_net": common,
        "require_shared_return_net": True,
        "basis": "Synthetic shared return requirement",
    }
    if common:
        assert ConnectorReturnDistributionRequirement.model_validate(
            values
        ).require_shared_return_net
    else:
        with pytest.raises(ValidationError, match="requires common return net review"):
            ConnectorReturnDistributionRequirement.model_validate(values)
