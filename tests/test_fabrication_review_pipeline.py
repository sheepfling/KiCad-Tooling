"""One captured fabrication source route feeds review and receipt hashing."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo import fabrication_review_pipeline
from kicad_tooling.hwrepo.fabrication_evidence_capture import (
    CapturedFabricationInputs,
    artifact_hashes_for_release,
)
from kicad_tooling.hwrepo.fabrication_review_pipeline import (
    FabricationReviewResults,
    review_fabrication_outputs,
)
from kicad_tooling.hwrepo.release_fabrication_copper_models import FabricationCopperReview

pytestmark = [pytest.mark.release_lint, pytest.mark.evidence_lint, pytest.mark.pcb_lint]

_FIXTURE = Path(__file__).parent / "fixtures/fabrication-copper-review/zone"


def _release_output(tmp_path: Path) -> Path:
    output = tmp_path / "release"
    fabrication = output / "fabrication"
    fabrication.mkdir(parents=True)
    for source in _FIXTURE.iterdir():
        shutil.copyfile(source, fabrication / source.name)
    return output


def _review(output: Path) -> FabricationReviewResults:
    return review_fabrication_outputs(
        output,
        copper_enabled=True,
        drill_enabled=False,
        kicad_version="10.0.5",
        coordinate_origin="absolute",
        expected_copper_layer_count=2,
        assembly_variant=None,
    )


def test_review_and_receipt_hashes_share_captured_gerber_bytes(tmp_path: Path) -> None:
    output = _release_output(tmp_path)

    results = _review(output)

    assert results.issues == ()
    assert results.copper is not None and results.copper.status == "MATCHED"
    assert results.evidence is not None
    hashes = artifact_hashes_for_release(output, results.evidence)
    for captured in results.evidence.files():
        name = captured.path.relative_to(output).as_posix()
        assert hashes[name] == captured.sha256


def test_pipeline_rejects_fabrication_mutation_during_review(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    output = _release_output(tmp_path)
    review = fabrication_review_pipeline.review_captured_fabrication_copper_connectivity

    def mutate_after_review(
        evidence: CapturedFabricationInputs,
        *,
        kicad_version: str,
        coordinate_origin: Literal["absolute", "plot"],
        expected_copper_layer_count: int,
        assembly_variant: str | None,
    ) -> FabricationCopperReview:
        result = review(
            evidence,
            kicad_version=kicad_version,
            coordinate_origin=coordinate_origin,
            expected_copper_layer_count=expected_copper_layer_count,
            assembly_variant=assembly_variant,
        )
        source = evidence.gerbers[0]
        source.path.write_bytes(b"changed after review")
        return result

    monkeypatch.setattr(
        fabrication_review_pipeline,
        "review_captured_fabrication_copper_connectivity",
        mutate_after_review,
    )

    results = _review(output)

    assert results.copper is not None and results.copper.status == "MATCHED"
    assert results.evidence is not None
    assert any("changed during review" in issue for issue in results.issues)
