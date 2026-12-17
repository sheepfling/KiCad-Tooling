"""Reproducibility identities for reviewed cohort measurements."""

from typing import Annotated

from pydantic import StringConstraints, model_validator

from .model_primitives import Digest, GitCommit, Identifier, StrictModel

PinnedImage = Annotated[str, StringConstraints(pattern=r"^[^@\s]+@sha256:[0-9a-f]{64}$")]
ExactVersion = Annotated[str, StringConstraints(pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$")]


class CohortArtifactIdentity(StrictModel):
    """An opaque artifact ID and content hash, without a local path."""

    id: Identifier
    sha256: Digest


class CohortNativeIdentity(StrictModel):
    """The exact native export toolchain and resulting artifact identities."""

    kicad_version: ExactVersion
    image: PinnedImage
    exports: tuple[CohortArtifactIdentity, ...]
    report_sha256: Digest

    @model_validator(mode="after")
    def unique_exports(self) -> "CohortNativeIdentity":
        image_name = self.image.split("@", 1)[0].rsplit("/", 1)[-1]
        if ":" in image_name and image_name.rsplit(":", 1)[1] != self.kicad_version:
            raise ValueError("Native image version tag must match the recorded KiCad version")
        if not self.exports or len({item.id for item in self.exports}) != len(self.exports):
            raise ValueError("Native export IDs must be nonempty and unique")
        return self


class CohortRunIdentity(StrictModel):
    """Source and implementation identities for one frozen trial."""

    baseline_commit: GitCommit
    candidate_commit: GitCommit
    source_commit: GitCommit | None = None
    sources: tuple[CohortArtifactIdentity, ...]
    native: CohortNativeIdentity | None = None

    @model_validator(mode="after")
    def unique_sources(self) -> "CohortRunIdentity":
        if not self.sources or len({item.id for item in self.sources}) != len(self.sources):
            raise ValueError("Cohort source IDs must be nonempty and unique")
        return self
