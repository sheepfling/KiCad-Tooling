"""Finding evidence stays typed, immutable, and fingerprint-stable across consumers."""

from __future__ import annotations

import hashlib
import json
from typing import get_type_hints

import pytest
from pydantic import BaseModel

from kicad_tooling.hwrepo.design_lint_candidate_aggregation import fingerprint
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_types import Candidate, CandidateEvidenceProjection
from kicad_tooling.hwrepo.finding_evidence import FindingEvidence
from kicad_tooling.hwrepo.findings_view_mapping import design_lint_finding
from kicad_tooling.hwrepo.findings_view_models import (
    FindingsViewReport,
    ReviewFinding,
    finding_fingerprint,
)

pytestmark = [pytest.mark.architecture, pytest.mark.design_lint]


def _schema_sha256(model: type[BaseModel]) -> str:
    payload = json.dumps(model.model_json_schema(), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def test_candidate_and_report_boundaries_share_the_named_evidence_type() -> None:
    assert get_type_hints(Candidate, include_extras=True)["evidence"] == FindingEvidence
    assert get_type_hints(CandidateEvidenceProjection, include_extras=True)["evidence"] == (
        FindingEvidence
    )
    assert get_type_hints(DesignLintFinding, include_extras=True)["evidence"] == FindingEvidence
    assert get_type_hints(ReviewFinding, include_extras=True)["evidence"] == FindingEvidence


def test_candidate_evidence_freezes_before_ignore_fingerprint_calculation() -> None:
    source = {"crossing_mm": ("50,40",)}
    candidate = Candidate(
        rule_id="schematic.unmarked_wire_crossing",
        subject="Unmarked crossing",
        message="Review the crossing.",
        evidence=source,
    )
    observed_fingerprint = fingerprint(candidate)

    source["crossing_mm"] = ("51,40",)

    assert candidate.evidence == {"crossing_mm": ("50,40",)}
    assert fingerprint(candidate) == observed_fingerprint
    with pytest.raises(TypeError):
        candidate.evidence["crossing_mm"] = ("52,40",)  # type: ignore[index]


@pytest.mark.parametrize(
    "evidence",
    [
        {"assigned_net": "SHARED_NET"},
        {"assigned_net": ("SHARED_NET", 4)},
        {4: ("SHARED_NET",)},
    ],
)
def test_candidate_evidence_rejects_values_outside_the_wire_contract(evidence: object) -> None:
    with pytest.raises(TypeError, match="Finding evidence"):
        Candidate(
            rule_id="schematic.unmarked_wire_crossing",
            subject="Unmarked crossing",
            message="Review the crossing.",
            evidence=evidence,  # type: ignore[arg-type]
        )


def test_lint_and_review_findings_detach_and_freeze_serialized_evidence() -> None:
    lint_evidence = {
        "schematic": ("kicad/controller.kicad_sch",),
        "crossing_mm": ("50,40",),
    }
    lint = DesignLintFinding(
        rule_id="schematic.unmarked_wire_crossing",
        fingerprint="1" * 64,
        subject="Unmarked crossing",
        message="Review the crossing.",
        evidence=lint_evidence,
        mode="review",
        disposition="OPEN",
    )
    lint_evidence["crossing_mm"] = ("51,40",)
    assert lint.evidence["crossing_mm"] == ("50,40",)
    assert lint.model_dump(mode="json")["evidence"] == {
        "schematic": ["kicad/controller.kicad_sch"],
        "crossing_mm": ["50,40"],
    }
    with pytest.raises(TypeError):
        lint.evidence["crossing_mm"] = ("52,40",)  # type: ignore[index]

    review_evidence = {"native_items": ("clearance at (10,20)",)}
    review = ReviewFinding(
        origin="DRC",
        rule="clearance",
        severity="error",
        title="Clearance violation",
        evidence=review_evidence,
    )
    review_fingerprint = finding_fingerprint(review)
    review_evidence["native_items"] = ("changed",)
    assert review.evidence["native_items"] == ("clearance at (10,20)",)
    assert finding_fingerprint(review) == review_fingerprint
    assert review.model_dump(mode="json")["evidence"] == {
        "native_items": ["clearance at (10,20)"],
    }
    with pytest.raises(TypeError):
        review.evidence["native_items"] = ("changed",)  # type: ignore[index]


def test_design_lint_view_preserves_ignore_identity_and_frozen_evidence() -> None:
    source = {"crossing_mm": ("50,40",)}
    lint = DesignLintFinding(
        rule_id="schematic.unmarked_wire_crossing",
        fingerprint="2" * 64,
        subject="Unmarked crossing",
        message="Review the crossing.",
        evidence=source,
        mode="review",
        disposition="IGNORED",
        reason="Accepted by the project review.",
    )
    source["crossing_mm"] = ("51,40",)

    projected = design_lint_finding(lint, {}, {}, "10.0.6")

    assert projected.fingerprint == lint.fingerprint
    assert projected.evidence == lint.evidence
    assert projected.severity == "review / IGNORED"
    assert finding_fingerprint(projected) == lint.fingerprint
    with pytest.raises(TypeError):
        projected.evidence["crossing_mm"] = ("52,40",)  # type: ignore[index]


def test_evidence_mapping_pins_current_json_schemas() -> None:
    # Pin the expanded report schema, including typed native evidence,
    # thermal-via coverage, status basis, and the expanded rule-ID enum.
    assert DesignLintFinding.model_json_schema()["properties"]["evidence"] == {
        "additionalProperties": {"items": {"type": "string"}, "type": "array"},
        "title": "Evidence",
        "type": "object",
    }
    assert _schema_sha256(DesignLintFinding) == (
        "78e9eedb1793176c8996ad09c7d9198cc2336ea9ade9d3b6dcaccd9eb57d31f8"
    )
    assert _schema_sha256(DesignLintReport) == (
        "5a23d39de2dd3c89a1ea89480a9624bf996bdf98fb0370b8156662a6cb176fdb"
    )
    assert _schema_sha256(ReviewFinding) == (
        "f9cbcc8c932b8893459c84d386ceb058f7486b3d629c7aecf20708c944ad530e"
    )
    assert _schema_sha256(FindingsViewReport) == (
        "737e5c7a4959fc0f33f314450635137a004602d08c8e8705ffbb8300082ea5df"
    )
