"""Project purchasing preferences and their source-write result."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Annotated, Literal, Self, TypeAlias

from pydantic import Field, PlainSerializer, StringConstraints, field_validator, model_validator

from .model_primitives import (
    Digest,
    Identifier,
    NonNegativeCount,
    PositiveCount,
    RepositoryPath,
    StrictModel,
)

DigiKeySku: TypeAlias = Annotated[str, StringConstraints(min_length=1)]
DigiKeySkuInventory: TypeAlias = Mapping[Identifier, DigiKeySku]


def serialize_digikey_sku_inventory(
    value: DigiKeySkuInventory,
) -> dict[Identifier, DigiKeySku]:
    """Keep preferences JSON as an object keyed by the caller's reference IDs."""
    return dict(value)


SerializedDigiKeySkuInventory: TypeAlias = Annotated[
    DigiKeySkuInventory,
    PlainSerializer(
        serialize_digikey_sku_inventory,
        return_type=dict[Identifier, DigiKeySku],
        when_used="always",
    ),
]


def freeze_digikey_sku_inventory(value: DigiKeySkuInventory) -> DigiKeySkuInventory:
    """Defensively copy exact supplier identifiers into a read-only preference map."""
    return MappingProxyType(dict(value))


class PurchasingSchemaModel(StrictModel):
    schema_version: Literal["1"] = "1"

    @field_validator("schema_version", mode="before")
    @classmethod
    def exact_schema_version(cls, value: object) -> str:
        if value != "1":
            raise ValueError("Unsupported purchasing schema version")
        return "1"


class PurchasingPreferences(PurchasingSchemaModel):
    """User-selected quantities and exact supplier IDs; no sourcing authority."""

    boards: PositiveCount = 1
    spare_percent: Annotated[int, Field(ge=0, le=100)] = 0
    spare_minimum: NonNegativeCount = 0
    digikey_skus: SerializedDigiKeySkuInventory = Field(default_factory=dict)

    @model_validator(mode="after")
    def exact_supplier_identifiers(self) -> Self:
        for identifier in self.digikey_skus.values():
            if identifier != identifier.strip() or any(
                ord(character) < 32 or ord(character) == 127 for character in identifier
            ):
                raise ValueError(
                    "DigiKey identifiers must be exact text without padding or control characters"
                )
        object.__setattr__(
            self,
            "digikey_skus",
            freeze_digikey_sku_inventory(self.digikey_skus),
        )
        return self


class McpPurchasingPreferencesResult(StrictModel):
    schema_version: Literal["1"] = "1"
    build_authorized: Literal[False] = False
    purchase_authorized: Literal[False] = False
    status: Literal["CREATED", "UPDATED"]
    project_id: Identifier
    path: RepositoryPath
    before_sha256: Digest | None = None
    after_sha256: Digest
    readback_sha256: Digest
    preferences: PurchasingPreferences
