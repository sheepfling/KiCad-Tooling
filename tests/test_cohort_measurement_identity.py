"""Validate frozen source and native-tool identities for cohort trials."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.cohort_measurement_identity import (
    CohortArtifactIdentity,
    CohortNativeIdentity,
    CohortRunIdentity,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


def _artifact():
    return CohortArtifactIdentity(id="synthetic", sha256="a" * 64)


def test_native_identity_requires_exact_tool_and_unique_artifacts():
    artifact = _artifact()
    native = CohortNativeIdentity(
        kicad_version="10.0.5",
        image="kicad:10.0.5@sha256:" + "b" * 64,
        exports=(artifact,),
        report_sha256="c" * 64,
    )
    identity = CohortRunIdentity(
        baseline_commit="a" * 40, candidate_commit="b" * 40, sources=(artifact,), native=native
    )
    assert identity.native == native
    for changes in (
        {"sources": ()},
        {"sources": (artifact, artifact)},
        {"native": native.model_copy(update={"exports": ()})},
    ):
        with pytest.raises(ValidationError):
            CohortRunIdentity.model_validate(identity.model_dump() | changes)
    for changes in ({"kicad_version": "10"}, {"image": "kicad:latest"}):
        with pytest.raises(ValidationError):
            CohortNativeIdentity.model_validate(native.model_dump() | changes)


def test_source_commit_optional_for_synthetic_trials():
    identity = CohortRunIdentity(
        baseline_commit="a" * 40, candidate_commit="b" * 40, sources=(_artifact(),)
    )
    assert identity.source_commit is None and identity.native is None


def test_native_image_tag_must_agree_with_version():
    data = {
        "kicad_version": "10.0.5",
        "image": "registry:5000/kicad:10.0.0@sha256:" + "b" * 64,
        "exports": (_artifact(),),
        "report_sha256": "c" * 64,
    }
    with pytest.raises(ValidationError, match="version tag"):
        CohortNativeIdentity(**data)
    data["image"] = "registry:5000/kicad@sha256:" + "b" * 64
    assert CohortNativeIdentity(**data).kicad_version == "10.0.5"
