"""Conservative matching of saved exclusion identities to native DRC rows."""

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.native_drc_findings import NativeDrcFinding, NativeDrcItem
from kicad_tooling.hwrepo.pcb_drc_exclusion_identity import (
    ordinary_drc_exclusion_identity,
    possible_drc_exclusion_findings,
)
from kicad_tooling.hwrepo.pcb_drc_project_settings import PcbDrcExclusion

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]

A = "00000000-0000-0000-0000-000000000001"
B = "00000000-0000-0000-0000-000000000010"
EXCLUSION = PcbDrcExclusion(f"clearance|-100|200|{A}|{B}", "reviewed")
FINDING = NativeDrcFinding(
    category="violations",
    rule="clearance",
    severity="error",
    description="Clearance",
    excluded=True,
    items=(NativeDrcItem("A", 0, 0, A), NativeDrcItem("B", 1, 1, B)),
)


def test_identity_and_unordered_native_items() -> None:
    identity = ordinary_drc_exclusion_identity(EXCLUSION)
    assert identity is not None
    assert (identity.x_nm, identity.y_nm, identity.item_uuids) == (-100, 200, (A, B))
    assert possible_drc_exclusion_findings(EXCLUSION, (FINDING,)) == (FINDING,)
    reversed_finding = replace(FINDING, items=tuple(reversed(FINDING.items)))
    assert possible_drc_exclusion_findings(EXCLUSION, (reversed_finding,)) == (reversed_finding,)


@pytest.mark.parametrize(
    "finding",
    (
        replace(FINDING, excluded=False),
        replace(FINDING, rule="shorting_items"),
        replace(FINDING, items=FINDING.items[:1]),
        replace(FINDING, items=(NativeDrcItem("A", 0, 0), FINDING.items[1])),
    ),
)
def test_unmatched_native_rows_are_not_inferred(finding: NativeDrcFinding) -> None:
    assert possible_drc_exclusion_findings(EXCLUSION, (finding,)) == ()


@pytest.mark.parametrize(
    "marker",
    (
        "clearance|bad|200|a|b",
        f"unconnected_items|1|2|F.Cu|0|{A}|{B}",
        f"starved_thermal|1|2|{A}|{B}|F.Cu",
        f"generic_error|1|2|{A}|F.Cu",
    ),
)
def test_unsupported_marker_forms_remain_unknown(marker: str) -> None:
    exclusion = PcbDrcExclusion(marker, "")
    assert ordinary_drc_exclusion_identity(exclusion) is None
    assert possible_drc_exclusion_findings(exclusion, (FINDING,)) == ()


def test_multiple_locations_remain_ambiguous() -> None:
    second = replace(FINDING, description="Another location")
    assert possible_drc_exclusion_findings(EXCLUSION, (FINDING, second)) == (FINDING, second)


def test_review_projection_labels_matches_as_possible() -> None:
    from kicad_tooling.hwrepo.findings_view_mapping import drc_finding

    projected = drc_finding(
        FINDING, None, "10.0.5", "mm", possible_exclusion_markers=(EXCLUSION.marker,)
    )
    assert projected.evidence["possible_saved_exclusion_markers"] == (EXCLUSION.marker,)
    assert (
        "possible_saved_exclusion_markers"
        not in drc_finding(FINDING, None, "10.0.5", "mm").evidence
    )


def test_unconnected_marker_uses_layer_and_marker_type_before_item_ids() -> None:
    exclusion = PcbDrcExclusion(f"unconnected_items|-100|200|F.Cu|0|{A}|{B}", "reviewed")
    finding = replace(FINDING, category="unconnected_items", rule="unconnected_items")
    assert ordinary_drc_exclusion_identity(exclusion) is None
    assert possible_drc_exclusion_findings(exclusion, (finding,)) == (finding,)
    assert possible_drc_exclusion_findings(exclusion, (replace(finding, excluded=False),)) == ()
    for marker in (
        f"unconnected_items|-100|200||0|{A}|{B}",
        f"unconnected_items|-100|200|F.Cu|bad|{A}|{B}",
        f"unconnected_items|-100|200|F.Cu|0|{A}|bad",
        f"unconnected_items|-100|200|{A}|{B}",
    ):
        assert possible_drc_exclusion_findings(PcbDrcExclusion(marker, ""), (finding,)) == ()
