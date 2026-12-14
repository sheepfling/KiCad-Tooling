"""Configurable source-bound review for exact-part peer pin-set differences."""

from __future__ import annotations

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.connector_footprint_peer_pin_inventory_variance import (
    connector_footprint_peer_pin_inventory_variances,
)
from kicad_tooling.hwrepo.models import DesignLintIgnore, DesignLintPolicy, DesignLintRuleOverride
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.connector_footprint_peer_support import lint_report
from tests.connector_peer_pin_inventory_variance_support import inventory_variance_netlist

RULE_ID = "connector.footprint_peer_pin_inventory_variance_part_id"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def _fault() -> NetlistContract:
    return inventory_variance_netlist()


def _findings(
    observed: NetlistContract,
    policy: DesignLintPolicy | None = None,
) -> tuple:
    return tuple(item for item in lint_report(observed, policy).findings if item.rule_id == RULE_ID)


def test_exact_part_peer_pin_inventory_difference_is_default_off_review() -> None:
    (off_finding,) = _findings(_fault())
    (review_finding,) = _findings(
        _fault(),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="review",
                    reason="Synthetic connector inventory case opts in to review.",
                ),
            )
        ),
    )

    assert off_finding.disposition == "RULE_OFF"
    assert review_finding.mode == "review"
    assert review_finding.subject == (
        "Synthetic two-contact connector [Synthetic:Connector_2x1] PART_ID SYNTHETIC-PART-001"
    )
    assert review_finding.evidence["peer_identity_basis"] == ("part_id",)
    assert review_finding.evidence["symbols"] == (
        "J1=Synthetic:GenericPort",
        "J2=Synthetic:GenericPortAlias",
    )
    assert review_finding.evidence["pin_inventories"] == ("J1=[1,2]", "J2=[1]")
    assert review_finding.evidence["differing_pin_numbers"] == ("2",)
    assert review_finding.evidence["assignments_at_differing_pins"] == (
        "J1.2=SUPPLY",
        "J2.2=<absent>",
    )
    assert "do not prove that either symbol is wrong" in review_finding.message


@pytest.mark.parametrize(
    "observed",
    (
        pytest.param(
            inventory_variance_netlist(inventories=(("1", "2"), ("1", "2"))),
            id="matching-inventory",
        ),
        pytest.param(inventory_variance_netlist(part_ids=(None, None)), id="missing-part-id"),
        pytest.param(
            inventory_variance_netlist(part_ids=("SYNTHETIC-A", "SYNTHETIC-B")),
            id="different-part-ids",
        ),
        pytest.param(inventory_variance_netlist(dnp=("J2",)), id="dnp-peer"),
        pytest.param(inventory_variance_netlist(same_symbol=True), id="same-native-symbol"),
        pytest.param(inventory_variance_netlist(inventories=(("1", "2"), ())), id="no-inventory"),
        pytest.param(
            inventory_variance_netlist(inventories=(("1", "1"), ("1",))),
            id="duplicate-pin-number",
        ),
    ),
)
def test_incomplete_or_ambiguous_peer_identity_stays_quiet(observed: NetlistContract) -> None:
    assert connector_footprint_peer_pin_inventory_variances(observed) == ()


def test_observed_assignment_outside_a_native_inventory_stays_quiet() -> None:
    observed = _fault().model_copy(update={"component_pin_numbers": {"J1": ("1",), "J2": ("1",)}})

    assert connector_footprint_peer_pin_inventory_variances(observed) == ()


def test_project_can_block_disable_or_exactly_ignore_the_finding() -> None:
    observed = _fault()
    (default,) = _findings(
        observed,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="review",
                    reason="Synthetic connector inventory case opts in to review.",
                ),
            )
        ),
    )
    (blocked,) = _findings(
        observed,
        DesignLintPolicy(
            rules=(DesignLintRuleOverride(rule_id=RULE_ID, mode="block", reason="Reviewed"),)
        ),
    )
    (disabled,) = _findings(
        observed,
        DesignLintPolicy(
            rules=(DesignLintRuleOverride(rule_id=RULE_ID, mode="off", reason="Not applicable"),)
        ),
    )
    (ignored,) = _findings(
        observed,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="review",
                    reason="Synthetic connector inventory case opts in to review.",
                ),
            ),
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=default.fingerprint,
                    reason="Reviewed against the approved pinout.",
                ),
            ),
        ),
    )

    assert blocked.mode == "block"
    assert disabled.disposition == "RULE_OFF"
    assert ignored.disposition == "IGNORED"


def test_candidate_cannot_be_rebound_to_different_native_inventory_rows() -> None:
    (candidate,) = connector_footprint_peer_pin_inventory_variances(_fault())

    with pytest.raises(ValueError, match="match current native pin rows"):
        replace(
            candidate.source_evidence,
            observations=tuple(reversed(candidate.source_evidence.observations)),
        )


def test_report_is_stable_under_mapping_order() -> None:
    observed = _fault()
    reordered = observed.model_copy(
        update={
            "components": dict(reversed(tuple(observed.components.items()))),
            "component_symbols": dict(reversed(tuple(observed.component_symbols.items()))),
            "component_pin_numbers": dict(reversed(tuple(observed.component_pin_numbers.items()))),
            "nets": dict(reversed(tuple(observed.nets.items()))),
        }
    )
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic connector inventory case opts in to review.",
            ),
        )
    )

    (first,) = _findings(observed, policy)
    (second,) = _findings(reordered, policy)
    assert (first.fingerprint, first.evidence) == (second.fingerprint, second.evidence)
