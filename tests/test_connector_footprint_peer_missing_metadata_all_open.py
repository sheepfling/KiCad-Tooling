"""Review all-open connector peer pins with incomplete native role metadata."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.connector_comparison_scope_types import ConnectorComparisonScope
from kicad_tooling.hwrepo.connector_footprint_peer_groups import (
    connector_footprint_peer_candidate_groups,
)
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_rule_types import DesignLintRuleId
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
    ProjectManifest,
    ValidationSummary,
)
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.connector_footprint_peer_support import (
    FOOTPRINT_ALL_OPEN_RULE_ID,
    lint_report,
)
from tests.design_lint_fixtures.connector_peer_missing_metadata_open import (
    missing_metadata_open_peer_netlist,
)
from tests.mcp_parity_support import semantic_design_lint_report
from tests.synthetic_design_lint_project import (
    run_design_lint_cli,
    synthetic_design_lint_project,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.interface_lint]

RULE_ID: DesignLintRuleId = "connector.footprint_peer_pin_missing_metadata_all_open"


def _all_open_peer_netlist() -> NetlistContract:
    return missing_metadata_open_peer_netlist(target_assignments=(None, None))


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_all_open_missing_metadata_peer_pin_is_reviewed() -> None:
    report = lint_report(_all_open_peer_netlist())
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)

    assert len(findings) == 1
    assert not any(item.rule_id == FOOTPRINT_ALL_OPEN_RULE_ID for item in report.findings)
    finding = findings[0]
    assert finding.mode == "review"
    assert finding.subject == "Synthetic peer metadata connector [Synthetic:Package] pin 1"
    assert finding.evidence["missing_metadata"] == ("J2.1: pin_function",)
    assert finding.evidence["assignments"] == (
        "J1.1=<unassigned>",
        "J2.1=<unassigned>",
    )
    assert finding.evidence["common_anchor_pin_numbers"] == ("2",)
    assert "do not establish a shared role" in finding.message


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    "missing_fields",
    (("pin_function",), ("pin_electrical_type",), ("pin_function", "pin_electrical_type")),
)
def test_all_open_candidate_accepts_each_missing_native_role_field(
    missing_fields: tuple[str, ...],
) -> None:
    observed = missing_metadata_open_peer_netlist(
        target_assignments=(None, None),
        missing_fields=missing_fields,
    )

    findings = tuple(item for item in lint_report(observed).findings if item.rule_id == RULE_ID)

    assert len(findings) == 1
    assert findings[0].evidence["assignments"] == (
        "J1.1=<unassigned>",
        "J2.1=<unassigned>",
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    ("target_assignments", "anchor_assignments", "dnp", "incomplete_inventory"),
    (
        (("UART_RX_NET", None), ("COMMON_REFERENCE", "COMMON_REFERENCE"), (), ()),
        ((None, None), ("ANCHOR_A", "ANCHOR_B"), (), ()),
        ((None, None), ("COMMON_REFERENCE", "COMMON_REFERENCE"), ("J2",), ()),
        ((None, None), ("COMMON_REFERENCE", "COMMON_REFERENCE"), (), ("J2",)),
    ),
    ids=("partial-open-owned-by-sibling-rule", "no-common-anchor", "dnp", "incomplete"),
)
def test_all_open_review_requires_complete_fitted_peers_and_anchor(
    target_assignments: tuple[str | None, str | None],
    anchor_assignments: tuple[str | None, str | None],
    dnp: tuple[str, ...],
    incomplete_inventory: tuple[str, ...],
) -> None:
    observed = missing_metadata_open_peer_netlist(
        target_assignments=target_assignments,
        anchor_assignments=anchor_assignments,
        dnp=dnp,
        incomplete_inventory=incomplete_inventory,
    )

    assert not any(item.rule_id == RULE_ID for item in lint_report(observed).findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_all_open_review_requires_available_native_metadata_to_agree() -> None:
    observed = _all_open_peer_netlist()
    functions = {**observed.pin_functions, "J1.1": "UART_TX", "J2.1": "UART_RX"}

    report = lint_report(observed.model_copy(update={"pin_functions": functions}))

    assert not any(item.rule_id == RULE_ID for item in report.findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    ("anchor_assignments", "expected_count"),
    (
        (("COMMON_REFERENCE", "COMMON_REFERENCE"), 1),
        (("ANCHOR_A", "ANCHOR_B"), 1),
        ((None, None), 1),
    ),
    ids=(
        "same-symbol-common-anchor-review",
        "same-symbol-split-anchor-review",
        "same-symbol-no-anchor-review",
    ),
)
def test_all_open_missing_metadata_same_symbol_peers_allow_no_common_anchor(
    anchor_assignments: tuple[str | None, str | None],
    expected_count: int,
) -> None:
    observed = missing_metadata_open_peer_netlist(
        target_assignments=(None, None),
        anchor_assignments=anchor_assignments,
        same_symbol_identity=True,
    )

    findings = tuple(item for item in lint_report(observed).findings if item.rule_id == RULE_ID)

    assert len(findings) == expected_count
    if expected_count:
        assert findings[0].mode == "review"
        assert findings[0].evidence["missing_metadata"] == (
            "J1.1: pin_function",
            "J2.1: pin_function",
        )
        assert findings[0].evidence["common_anchor_pin_numbers"] == (
            ("2",) if anchor_assignments == ("COMMON_REFERENCE", "COMMON_REFERENCE") else ()
        )
        if not findings[0].evidence["common_anchor_pin_numbers"]:
            assert "same exact native symbol identity" in findings[0].message


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_same_symbol_all_open_contact_with_complete_metadata_is_quiet_without_anchor() -> None:
    observed = missing_metadata_open_peer_netlist(
        target_assignments=(None, None),
        anchor_assignments=("ANCHOR_A", "ANCHOR_B"),
        same_symbol_identity=True,
    )
    complete_functions = {"J1.1": "UNUSED", "J2.1": "UNUSED"}
    observed = observed.model_copy(
        update={"pin_functions": {**observed.pin_functions, **complete_functions}}
    )

    findings = tuple(item for item in lint_report(observed).findings if item.rule_id == RULE_ID)

    assert findings == ()


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_same_symbol_peer_grouping_is_opt_in_for_the_all_open_rule() -> None:
    observed = missing_metadata_open_peer_netlist(
        target_assignments=(None, None),
        same_symbol_identity=True,
    )

    assert connector_footprint_peer_candidate_groups(observed) == ()
    assert (
        len(
            connector_footprint_peer_candidate_groups(
                observed,
                include_same_symbol_peers=True,
            )
        )
        == 1
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_all_open_review_does_not_compare_independently_scoped_peers() -> None:
    from kicad_tooling.hwrepo.connector_footprint_peer_missing_metadata_all_open import (
        connector_footprint_peer_pin_missing_metadata_all_open,
    )

    candidates = connector_footprint_peer_pin_missing_metadata_all_open(
        _all_open_peer_netlist(),
        peer_assignment_groups={
            "J1": ConnectorComparisonScope("port-a", "Independent synthetic port A"),
            "J2": ConnectorComparisonScope("port-b", "Independent synthetic port B"),
        },
    )

    assert candidates == ()


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    "same_symbol_identity",
    (False, True),
    ids=("distinct-symbol-peers", "same-symbol-peers"),
)
def test_all_open_metadata_finding_is_stable_under_mapping_order(
    same_symbol_identity: bool,
) -> None:
    observed = (
        missing_metadata_open_peer_netlist(
            target_assignments=(None, None),
            anchor_assignments=("ANCHOR_A", "ANCHOR_B"),
            same_symbol_identity=True,
        )
        if same_symbol_identity
        else _all_open_peer_netlist()
    )
    reordered = observed.model_copy(
        update={
            "components": dict(reversed(tuple(observed.components.items()))),
            "nets": dict(reversed(tuple(observed.nets.items()))),
            "component_symbols": dict(reversed(tuple(observed.component_symbols.items()))),
            "component_pin_numbers": dict(reversed(tuple(observed.component_pin_numbers.items()))),
            "pin_functions": dict(reversed(tuple(observed.pin_functions.items()))),
            "pin_electrical_types": dict(reversed(tuple(observed.pin_electrical_types.items()))),
        }
    )
    original = next(item for item in lint_report(observed).findings if item.rule_id == RULE_ID)
    shuffled = next(item for item in lint_report(reordered).findings if item.rule_id == RULE_ID)

    assert (shuffled.fingerprint, shuffled.evidence) == (original.fingerprint, original.evidence)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_all_open_metadata_review_obeys_project_policy() -> None:
    observed = _all_open_peer_netlist()
    finding = next(item for item in lint_report(observed).findings if item.rule_id == RULE_ID)
    blocked = lint_report(
        observed,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="block",
                    reason="Synthetic policy requires this review before fabrication.",
                ),
            )
        ),
    )
    disabled = lint_report(
        observed,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="off",
                    reason="Synthetic policy disposition covers the unclassified contacts.",
                ),
            )
        ),
    )
    ignored = lint_report(
        observed,
        DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=finding.fingerprint,
                    reason="Synthetic review accepts the two intentionally open contacts.",
                ),
            )
        ),
    )

    assert blocked.status == "FAIL"
    assert next(item for item in blocked.findings if item.rule_id == RULE_ID).mode == "block"
    assert next(item for item in disabled.findings if item.rule_id == RULE_ID).disposition == (
        "RULE_OFF"
    )
    assert next(item for item in ignored.findings if item.rule_id == RULE_ID).disposition == (
        "IGNORED"
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parity_lint
@pytest.mark.slow
def test_all_open_missing_metadata_review_matches_cli_and_mcp(tmp_path: Path) -> None:
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic parity checks use the shared typed lint service.",
            ),
        )
    )
    root, summary_path = synthetic_design_lint_project(tmp_path, policy)
    manifest_path = root / "projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "connector_inventory_review": ConnectorInventoryReview(
                    basis="Synthetic parity fixture reviews both connector symbols."
                ),
                "connector_reviews": tuple(
                    ConnectorInterfaceReview(
                        reference=reference,
                        disposition="not_applicable",
                        basis="Synthetic connector is only a lint fixture.",
                    )
                    for reference in ("J1", "J2")
                ),
            }
        ),
    )
    summary = read_model(summary_path, ValidationSummary)
    netlist_path = summary_path.parent / "netlist.xml"

    async def inspect_mcp() -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {
                    "project_id": "controller",
                    "native_summary": summary_path.relative_to(root).as_posix(),
                },
            )
            assert not result.is_error, result.content
            assert result.structured_content is not None
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    scenarios = (
        (_all_open_peer_netlist(), 1),
        (
            missing_metadata_open_peer_netlist(
                target_assignments=(None, None),
                anchor_assignments=("ANCHOR_A", "ANCHOR_B"),
            ),
            0,
        ),
        (
            missing_metadata_open_peer_netlist(
                target_assignments=(None, None),
                same_symbol_identity=True,
            ),
            1,
        ),
        (
            missing_metadata_open_peer_netlist(
                target_assignments=(None, None),
                anchor_assignments=("ANCHOR_A", "ANCHOR_B"),
                same_symbol_identity=True,
            ),
            1,
        ),
        (
            missing_metadata_open_peer_netlist(
                target_assignments=(None, None),
                anchor_assignments=("ANCHOR_A", "ANCHOR_B"),
                part_ids=("SYNTHETIC-PART-42", "SYNTHETIC-PART-42"),
            ),
            1,
        ),
        (
            missing_metadata_open_peer_netlist(
                target_assignments=(None, None),
                anchor_assignments=("ANCHOR_A", "ANCHOR_B"),
                part_ids=("SYNTHETIC-PART-42", "SYNTHETIC-PART-43"),
            ),
            0,
        ),
        (
            missing_metadata_open_peer_netlist(
                target_assignments=(None, None),
                anchor_assignments=("ANCHOR_A", "ANCHOR_B"),
                same_symbol_identity=True,
            ).model_copy(
                update={
                    "pin_functions": {
                        "J1.1": "UNUSED",
                        "J2.1": "UNUSED",
                        "J1.2": "2",
                        "J2.2": "2",
                    }
                }
            ),
            0,
        ),
    )
    for observed, expected_count in scenarios:
        netlist_path.write_text(peer_pin_netlist_xml(observed), encoding="utf-8")
        write_model(
            summary_path,
            summary.model_copy(
                update={
                    "artifacts_sha256": {
                        **summary.artifacts_sha256,
                        "netlist.xml": digest(netlist_path),
                    }
                }
            ),
        )
        process = run_design_lint_cli(tmp_path, root, summary_path)
        assert process.returncode in {0, 1}, process.stderr + process.stdout
        cli_report = DesignLintReport.model_validate_json(process.stdout)
        mcp_report = asyncio.run(inspect_mcp())

        assert semantic_design_lint_report(cli_report) == semantic_design_lint_report(mcp_report)
        assert sum(item.rule_id == RULE_ID for item in cli_report.findings) == expected_count
