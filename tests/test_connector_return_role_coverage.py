"""Focused connector coverage checks for a single review theme."""

from __future__ import annotations

import hashlib

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate
from kicad_tooling.hwrepo.contracts import model_json_bytes
from kicad_tooling.hwrepo.design_lint import (
    DesignLintEvaluationRequest,
    text_report,
)
from kicad_tooling.hwrepo.design_lint import (
    evaluate_request as evaluate_design_lint_request,
)
from kicad_tooling.hwrepo.design_lint_component_coverage import ComponentMapCoverageInputs
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.interface_catalog_models import InterfaceCatalogSourceIdentity
from kicad_tooling.hwrepo.models import (
    ConnectorCoverageReport,
    ContractCoachReport,
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
    NetlistContract,
)
from tests.design_lint_fixtures.connector_coverage import (
    connector_return_role_catalog,
    connector_return_role_netlist,
    connector_return_role_reviews,
    inventory_review,
)
from tests.design_lint_fixtures.connector_mixed_return import (
    two_usb_one_serial_return_case,
)

pytestmark = [
    pytest.mark.connector_lint,
    pytest.mark.design_lint,
    pytest.mark.return_path_lint,
]


def _source_bound_return_report(
    project_id: str,
    netlist: NetlistContract,
    coverage: ConnectorCoverageReport,
    *,
    current_catalog_sha256: str,
    policy: DesignLintPolicy | None = None,
) -> DesignLintReport:
    netlist_sha256 = hashlib.sha256(model_json_bytes(netlist)).hexdigest()
    return evaluate_design_lint_request(
        DesignLintEvaluationRequest(
            project_id=project_id,
            coach=ContractCoachReport(
                status="READY_FOR_REVIEW",
                project_id=project_id,
                observed=netlist,
                netlist_sha256=netlist_sha256,
            ),
            policy=policy if policy is not None else DesignLintPolicy(),
            component_map_coverage=ComponentMapCoverageInputs(connector_coverage=coverage),
            current_interface_catalog_source_identity=InterfaceCatalogSourceIdentity(
                path="catalog/interfaces.json",
                sha256=current_catalog_sha256,
            ),
        )
    )


def test_reviewed_return_roles_refine_connector_net_heuristics() -> None:
    def role_coverage(
        netlist: NetlistContract,
        *,
        catalog_sha256: str | None = "b" * 64,
    ) -> ConnectorCoverageReport:
        return evaluate(
            netlist,
            ("usb-interface", "serial-interface"),
            connector_return_role_reviews(),
            interfaces=connector_return_role_catalog(),
            interface_catalog_path="catalog/interfaces.json",
            interface_catalog_sha256=catalog_sha256,
            inventory_review=inventory_review(),
            netlist_sha256=hashlib.sha256(model_json_bytes(netlist)).hexdigest(),
        )

    split = connector_return_role_netlist()
    split_coverage = role_coverage(split)
    assert (split_coverage.status) == ("COMPLETE")
    assert (
        next(entry for entry in split_coverage.entries if entry.reference == "J2")
        .mapped_pins[2]
        .role
    ) == ("return")

    split_report = _source_bound_return_report(
        "synthetic-reviewed-return-split",
        split,
        split_coverage,
        current_catalog_sha256="b" * 64,
    )
    assert (split_report.status) == ("REVIEW")
    return_finding = next(
        finding
        for finding in split_report.findings
        if finding.rule_id == "connector.repeated_pin_function"
    )
    assert (dict(return_finding.evidence)) == (
        {
            "J1.3": ("USB_RETURN",),
            "J2.3": ("SERIAL_RETURN",),
            "role_classification_sources": (
                "J1.3: project interface catalog role=return; native symbol function=GND",
                "J2.3: project interface catalog role=return; native symbol function=Pin_3",
            ),
        }
    )
    assert ("role classification alone does not require commonality") in (return_finding.message)
    rendered_split = text_report(split_report)
    assert (f"Interface catalog: catalog/interfaces.json ({'b' * 64})") in (rendered_split)
    assert (
        "role_classification_sources: J1.3: project interface catalog role=return; "
        "native symbol function=GND, "
        "J2.3: project interface catalog role=return; native symbol function=Pin_3"
    ) in (rendered_split)
    assert ("Interface pin 3 (RETURN) maps to J2.3: role=return") in (rendered_split)
    assert ("connector.no_connected_return") not in (
        {finding.rule_id for finding in split_report.findings}
    )

    source_interfaces = connector_return_role_catalog()
    reordered_interfaces = {
        interface_id: interface.model_copy(update={"pins": tuple(reversed(interface.pins))})
        for interface_id, interface in reversed(tuple(source_interfaces.items()))
    }
    reordered_reviews = tuple(
        review.model_copy(
            update={
                "pin_map": dict(reversed(tuple(review.pin_map.items()))),
                "unlisted_pin_reasons": dict(reversed(tuple(review.unlisted_pin_reasons.items()))),
            }
        )
        for review in reversed(connector_return_role_reviews())
    )
    reordered_coverage = evaluate(
        split,
        ("serial-interface", "usb-interface"),
        reordered_reviews,
        interfaces=reordered_interfaces,
        interface_catalog_path="catalog/interfaces.json",
        interface_catalog_sha256="b" * 64,
        inventory_review=inventory_review(),
        netlist_sha256=hashlib.sha256(model_json_bytes(split)).hexdigest(),
    )
    reordered_report = _source_bound_return_report(
        "synthetic-reviewed-return-split",
        split,
        reordered_coverage,
        current_catalog_sha256="b" * 64,
    )
    assert (reordered_coverage) == (split_coverage)
    assert (reordered_report) == (split_report)

    disabled_report = _source_bound_return_report(
        "synthetic-reviewed-return-split-disabled",
        split,
        split_coverage,
        current_catalog_sha256="b" * 64,
        policy=DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id="connector.repeated_pin_function",
                    mode="off",
                    reason="Synthetic project intentionally isolates these interface returns",
                ),
            )
        ),
    )
    assert (disabled_report.status) == ("PASS")
    assert (len(disabled_report.findings)) == (1)
    assert (disabled_report.findings[0].mode) == ("off")
    assert (disabled_report.findings[0].disposition) == ("RULE_OFF")

    unbound_catalog_report = _source_bound_return_report(
        "synthetic-unbound-return-catalog",
        split,
        role_coverage(split, catalog_sha256=None),
        current_catalog_sha256="b" * 64,
    )
    assert unbound_catalog_report.status == "BLOCKED"
    assert unbound_catalog_report.connector_coverage is not None
    assert unbound_catalog_report.connector_coverage.status == "BLOCKED"
    assert unbound_catalog_report.connector_coverage.entries == ()

    incomplete_coverage = split_coverage.model_copy(
        update={
            "status": "INCOMPLETE",
            "entries": tuple(
                entry.model_copy(update={"status": "INCOMPLETE"})
                for entry in split_coverage.entries
            ),
        }
    )
    incomplete_map_report = _source_bound_return_report(
        "synthetic-incomplete-return-map",
        split,
        incomplete_coverage,
        current_catalog_sha256="b" * 64,
    )
    assert ("connector.no_connected_return") in (
        {finding.rule_id for finding in incomplete_map_report.findings}
    )

    common = connector_return_role_netlist(common_return=True)
    common_coverage = role_coverage(common)
    common_report = _source_bound_return_report(
        "synthetic-reviewed-common-return",
        common,
        common_coverage,
        current_catalog_sha256="b" * 64,
    )
    assert (common_report.status) == ("PASS")
    assert not (common_report.findings)

    open_return = connector_return_role_netlist(common_return=True, open_return=True)
    open_return_report = _source_bound_return_report(
        "synthetic-reviewed-open-return",
        open_return,
        role_coverage(open_return),
        current_catalog_sha256="b" * 64,
    )
    assert (open_return_report.status) == ("REVIEW")
    return_pin_finding = next(
        finding
        for finding in open_return_report.findings
        if finding.rule_id == "connector.repeated_pin_function"
    )
    assert (return_pin_finding.evidence["J2.3"]) == (())
    assert ("connector.no_connected_return") not in (
        {finding.rule_id for finding in open_return_report.findings}
    )

    open_supply = connector_return_role_netlist(common_return=True, open_supply=True)
    open_supply_report = _source_bound_return_report(
        "synthetic-reviewed-open-supply",
        open_supply,
        role_coverage(open_supply),
        current_catalog_sha256="b" * 64,
    )
    supply_pin_finding = next(
        finding
        for finding in open_supply_report.findings
        if finding.rule_id == "connector.unconnected_supply_pin"
    )
    assert (supply_pin_finding.subject) == ("J2.4: V+")
    assert (supply_pin_finding.evidence["role_source"]) == (("project interface catalog",))

    stale_netlist = common.model_copy(
        update={
            "nets": {
                "COMMON_RETURN": ("J1.3",),
                "SERIAL_RETURN": ("J2.3",),
                "USB_DATA_1": ("J1.1",),
                "USB_DATA_2": ("J1.2",),
                "SERIAL_TX": ("J2.1",),
                "SERIAL_RX": ("J2.2",),
                "SERIAL_SUPPLY": ("J2.4",),
            }
        }
    )
    stale_report = _source_bound_return_report(
        "synthetic-stale-return-coverage",
        stale_netlist,
        common_coverage,
        current_catalog_sha256="b" * 64,
    )
    assert stale_report.status == "BLOCKED"
    assert stale_report.connector_coverage is not None
    assert stale_report.connector_coverage.status == "BLOCKED"


def test_split_return_across_two_usb_and_one_serial_peer_group_is_reviewed() -> None:
    def report(
        netlist: NetlistContract,
        coverage: ConnectorCoverageReport,
        project_id: str,
        *,
        policy: DesignLintPolicy | None = None,
    ):
        return _source_bound_return_report(
            project_id,
            netlist,
            coverage,
            policy=policy,
            current_catalog_sha256="9" * 64,
        )

    observed, split_coverage = two_usb_one_serial_return_case(common_return=False)
    split_report = report(observed, split_coverage, "synthetic-two-usb-one-serial-split-return")
    split_findings = tuple(
        finding
        for finding in split_report.findings
        if finding.rule_id == "connector.repeated_pin_function"
    )

    assert split_report.status == "REVIEW"
    assert len(split_findings) == 1
    connector_pin_evidence = {
        pin
        for finding in split_findings
        for pin in finding.evidence
        if pin in {"J1.1", "J1.2", "J1.3", "J2.1", "J2.2", "J2.3", "J2.4", "J3.1", "J3.2", "J3.3"}
    }
    assert connector_pin_evidence == {
        "J1.3",
        "J2.3",
        "J3.3",
    }
    assert all(item.mode == "review" for item in split_findings)

    ignored_report = report(
        observed,
        split_coverage,
        "synthetic-two-usb-one-serial-split-return",
        policy=DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id="connector.repeated_pin_function",
                    fingerprint=split_findings[0].fingerprint,
                    reason="Synthetic project review accepts these intentionally isolated returns",
                ),
            )
        ),
    )
    ignored_return_findings = tuple(
        finding
        for finding in ignored_report.findings
        if finding.rule_id == "connector.repeated_pin_function"
    )
    assert ignored_report.status == "REVIEW"
    assert len(ignored_return_findings) == 1
    assert ignored_return_findings[0].disposition == "IGNORED"
    assert any(
        finding.rule_id == "signal.named_pair_without_reviewed_requirement"
        and finding.disposition == "OPEN"
        for finding in ignored_report.findings
    )

    common, common_coverage = two_usb_one_serial_return_case(common_return=True)
    common_report = report(common, common_coverage, "synthetic-two-usb-one-serial-common-return")
    assert not any(
        finding.rule_id == "connector.repeated_pin_function" for finding in common_report.findings
    )


@pytest.mark.design_lint_rule(rule_id="connector.repeated_pin_function")
def test_all_open_mapped_returns_across_usb_and_serial_peers_need_review() -> None:
    observed, coverage = two_usb_one_serial_return_case(
        common_return=False,
        all_returns_open=True,
        return_comparison_groups={
            "J1": "external-returns",
            "J2": "external-returns",
            "J3": "external-returns",
        },
    )
    report = _source_bound_return_report(
        "synthetic-two-usb-one-serial-all-open-return",
        observed,
        coverage,
        current_catalog_sha256="9" * 64,
    )

    findings = tuple(
        finding
        for finding in report.findings
        if finding.rule_id == "connector.repeated_pin_function"
    )
    assert report.status == "REVIEW"
    assert coverage.status == "COMPLETE"
    assert len(findings) == 1
    assert {pin: findings[0].evidence[pin] for pin in ("J1.3", "J2.3", "J3.3")} == {
        "J1.3": (),
        "J2.3": (),
        "J3.3": (),
    }
    assert findings[0].evidence["return_comparison_group"] == ("external-returns",)
    assert "common, bonded, or intentionally isolated" in findings[0].message
    assert "connector.no_connected_return" not in {item.rule_id for item in report.findings}

    common, common_coverage = two_usb_one_serial_return_case(common_return=True)
    control = _source_bound_return_report(
        "synthetic-two-usb-one-serial-common-return",
        common,
        common_coverage,
        current_catalog_sha256="9" * 64,
    )
    assert not any(item.rule_id == "connector.repeated_pin_function" for item in control.findings)
