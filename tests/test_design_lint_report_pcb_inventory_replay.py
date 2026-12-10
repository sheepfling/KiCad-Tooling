"""Saved PCB inventory reports replay complete source-bound candidates."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from kicad_tooling.hwrepo.design_lint_finding_identity import candidate_fingerprint
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_pcb_inventory_candidates import (
    scan_pcb_inventory_candidates,
)
from kicad_tooling.hwrepo.design_lint_report_pcb_inventory_validation import (
    validate_pcb_inventory_report_findings,
)
from kicad_tooling.hwrepo.pcb_board_only_footprint_models import (
    PcbBoardOnlyFootprintCoverage,
)
from kicad_tooling.hwrepo.pcb_component_inventory import (
    PcbComponentInventoryCoverageInput,
    PcbComponentInventoryRuleModes,
    PcbComponentInventorySourceIdentity,
    evaluate_component_inventory_coverage,
)
from kicad_tooling.hwrepo.pcb_component_inventory_models import (
    PcbComponentInventoryCoverageReport,
)
from kicad_tooling.hwrepo.pcb_required_fitted_reference_models import (
    PcbRequiredFittedReference,
    PcbRequiredFittedReferenceCoverage,
    PcbRequiredFittedReferenceMap,
)
from tests.design_lint_fixtures.pcb_component_inventory import (
    BOARD_SHA256,
    NETLIST_SHA256,
    PROBE_SHA256,
    SNAPSHOT_SHA256,
    netlist,
    snapshot,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]

_RULE_IDS = {
    "pcb.schematic_component_inventory",
    "pcb.schematic_pcb_dnp_mismatch",
    "pcb.schematic_pcb_value_mismatch",
    "pcb.schematic_pcb_pad_net_mismatch",
    "pcb.board_only_footprint",
    "pcb.required_fitted_reference",
}


def _coverage():
    observed = netlist(
        components={
            "U1": "Expected:Package",
            "U2": "Synthetic:Matched",
            "U3": "Synthetic:Matched",
        },
        values={"U1": "1k", "U2": "2k", "U3": "3k"},
        nets={"SCHEMATIC": ("U3.1",)},
    )
    board = snapshot(
        "U1",
        "U2",
        "U3",
        "H1",
        schema_version="13",
        footprint_by_reference={
            "U1": "Observed:Package",
            "U2": "Synthetic:Matched",
            "U3": "Synthetic:Matched",
            "H1": "Mechanical:Hole",
        },
        dnp_by_reference={"U2": True},
        value_by_reference={"U1": "2k", "U2": "2k", "U3": "3k"},
        pad_net_by_reference={"U3.1": "BOARD"},
    )
    required = PcbRequiredFittedReferenceMap(
        basis="synthetic reviewed assembly requirement",
        requirements=(
            PcbRequiredFittedReference(
                reference="U1",
                footprint="Expected:Package",
                basis="must be fitted in this assembly",
            ),
        ),
    )
    return evaluate_component_inventory_coverage(
        PcbComponentInventoryCoverageInput(
            netlist=observed,
            snapshot=board,
            source_identity=PcbComponentInventorySourceIdentity(
                netlist_sha256=NETLIST_SHA256,
                board_path="synthetic/controller.kicad_pcb",
                board_sha256=BOARD_SHA256,
                snapshot_path="build/design-lint/native/snapshot.json",
                snapshot_sha256=SNAPSHOT_SHA256,
                probe_sha256=PROBE_SHA256,
            ),
            rule_modes=PcbComponentInventoryRuleModes(
                inventory="review",
                population="review",
                value="review",
                pad_net="review",
                board_only="review",
                required_fitted_reference="review",
            ),
            required_fitted_reference_map=required,
        )
    )


def _findings() -> tuple[DesignLintFinding, ...]:
    return tuple(
        DesignLintFinding(
            rule_id=candidate.rule_id,
            fingerprint=candidate_fingerprint(candidate),
            subject=candidate.subject,
            message=candidate.message,
            evidence=candidate.evidence,
            mode="review",
            disposition="OPEN",
        )
        for candidate in scan_pcb_inventory_candidates(_coverage())
    )


def _changed_finding(
    finding: DesignLintFinding,
    change: Callable[[dict[str, object]], None],
) -> DesignLintFinding:
    fields = finding.model_dump()
    change(fields)
    return DesignLintFinding.model_validate(fields)


def test_schema_44_replays_each_live_pcb_inventory_rule_family() -> None:
    coverage = _coverage()
    findings = _findings()

    assert {finding.rule_id for finding in findings} == _RULE_IDS
    validate_pcb_inventory_report_findings(
        coverage,
        findings,
        complete=True,
        schema_version="44",
    )


@pytest.mark.parametrize("rule_id", sorted(_RULE_IDS))
def test_schema_44_rejects_changed_candidate_subject_without_count_change(rule_id: str) -> None:
    coverage = _coverage()
    findings = _findings()
    tampered = tuple(
        _changed_finding(item, lambda fields: fields.update(subject="altered subject"))
        if item.rule_id == rule_id
        else item
        for item in findings
    )

    with pytest.raises(ValueError, match="PCB inventory findings"):
        validate_pcb_inventory_report_findings(
            coverage,
            tampered,
            complete=True,
            schema_version="44",
        )


@pytest.mark.parametrize("field", ["message", "evidence", "fingerprint"])
def test_schema_44_rejects_changed_projection_fields(field: str) -> None:
    coverage = _coverage()
    findings = _findings()
    target = findings[0]

    def change(fields: dict[str, object]) -> None:
        if field == "message":
            fields["message"] = "altered message"
        elif field == "fingerprint":
            fields["fingerprint"] = "f" * 64
        else:
            evidence = dict(target.evidence)
            key = next(iter(evidence))
            evidence[key] = ("altered evidence",)
            fields["evidence"] = evidence

    tampered = tuple(
        _changed_finding(item, change) if item is target else item for item in findings
    )
    with pytest.raises(ValueError, match="PCB inventory findings"):
        validate_pcb_inventory_report_findings(
            coverage,
            tampered,
            complete=True,
            schema_version="44",
        )


def test_schema_43_retains_count_only_compatibility_and_incomplete_scan_skip() -> None:
    coverage = _coverage()
    findings = _findings()
    tampered = tuple(
        _changed_finding(item, lambda fields: fields.update(subject="legacy altered subject"))
        for item in findings
    )

    validate_pcb_inventory_report_findings(
        coverage,
        tampered,
        complete=True,
        schema_version="43",
    )
    validate_pcb_inventory_report_findings(
        coverage,
        (),
        complete=False,
        schema_version="44",
    )


def test_schema_44_replays_blocked_candidates_for_all_inventory_routes() -> None:
    coverage = PcbComponentInventoryCoverageReport(
        status="BLOCKED",
        issue="native inventory unavailable",
        value_comparison_status="BLOCKED",
        value_comparison_issue="native values unavailable",
        pad_net_comparison_status="BLOCKED",
        pad_net_comparison_issue="native pad assignments unavailable",
        board_only_footprint_coverage=PcbBoardOnlyFootprintCoverage(
            status="BLOCKED",
            mode="review",
            issue="board-only comparison unavailable",
        ),
        required_fitted_reference_coverage=PcbRequiredFittedReferenceCoverage(
            status="BLOCKED",
            mode="review",
            issue="required-reference comparison unavailable",
        ),
    )
    candidates = scan_pcb_inventory_candidates(coverage)
    findings = tuple(
        DesignLintFinding(
            rule_id=candidate.rule_id,
            fingerprint=candidate_fingerprint(candidate),
            subject=candidate.subject,
            message=candidate.message,
            evidence=candidate.evidence,
            mode="review",
            disposition="OPEN",
        )
        for candidate in candidates
    )

    assert {finding.rule_id for finding in findings} == _RULE_IDS
    validate_pcb_inventory_report_findings(
        coverage,
        findings,
        complete=True,
        schema_version="44",
    )
