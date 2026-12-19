"""Source-bound native evidence retained by board-only lint reports."""

from typing import Literal

from pydantic import model_validator

from .model_primitives import Digest, NonEmptyText, RepositoryPath, StrictModel
from .source_state_models import SourceHashInventory


class BoardOnlyLintEvidence(StrictModel):
    """Identity of the exact board and native DRC receipt used for inspection."""

    project_path: RepositoryPath
    project_sha256: Digest
    board_path: RepositoryPath
    board_sha256: Digest
    rules_path: RepositoryPath
    rules_sha256: Digest | None
    summary_path: RepositoryPath
    summary_sha256: Digest
    drc_path: RepositoryPath
    drc_sha256: Digest
    command_sha256: Digest
    kicad_version: NonEmptyText
    toolchain_image: NonEmptyText
    native_drc_status: Literal["PASS", "FAIL"]

    def validate_sources(self, sources: SourceHashInventory) -> None:
        """Require the retained board inputs to match the report inventory."""
        for path, expected in (
            (self.project_path, self.project_sha256),
            (self.board_path, self.board_sha256),
            (self.rules_path, self.rules_sha256),
        ):
            if sources.get(path) != expected:
                raise ValueError("Board-only evidence differs from report source inventory")

    @model_validator(mode="after")
    def distinct_inputs(self) -> "BoardOnlyLintEvidence":
        if len({self.project_path, self.board_path, self.rules_path}) != 3:
            raise ValueError("Board-only source identities must be distinct")
        return self
