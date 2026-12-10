"""MCP input DTOs for the PCB 3D model workflow."""

from __future__ import annotations

from typing import Annotated

from pydantic import Field

from .model_primitives import Digest, RepositoryPath, StrictModel


class McpModelMapAssignment(StrictModel):
    """MCP JSON-array input, converted to an immutable domain assignment at the adapter."""

    reference: Annotated[str, Field(min_length=1)]
    model: str
    candidate_assets: list[RepositoryPath] = Field(default_factory=list)
    model_sha256: Digest | None = None
