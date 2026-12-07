"""Source-bound context for global schematic power-symbol names."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType

from pydantic import field_serializer, model_validator

from .model_primitives import Digest, RepositoryPath, StrictModel
from .schematic_geometry_source import source_tree_sha256


class SchematicPowerSymbolNames(StrictModel):
    """Global power-symbol values found in one verified schematic tree."""

    source_tree_sha256: Digest
    source_hashes: Mapping[RepositoryPath, Digest]
    netlist_sha256: Digest
    names: tuple[str, ...] = ()

    @model_validator(mode="after")
    def source_and_names_are_canonical(self) -> SchematicPowerSymbolNames:
        hashes = dict(self.source_hashes)
        if not hashes or source_tree_sha256(hashes) != self.source_tree_sha256:
            raise ValueError("Power-symbol names must bind a non-empty schematic source tree")
        if (
            any(not name.strip() for name in self.names)
            or len(self.names) != len(set(self.names))
            or self.names != tuple(sorted(self.names, key=lambda name: (name.casefold(), name)))
        ):
            raise ValueError("Power-symbol names must be unique and canonically ordered")
        object.__setattr__(self, "source_hashes", MappingProxyType(hashes))
        return self

    @field_serializer("source_hashes")
    def serialize_source_hashes(
        self, source_hashes: Mapping[RepositoryPath, Digest]
    ) -> dict[str, str]:
        return dict(source_hashes)

    def contains(self, name: str) -> bool:
        """Match a named global power symbol without case-folding net identity."""
        return name in self.names
