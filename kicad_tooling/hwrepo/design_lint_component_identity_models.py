"""Native component identity records retained for revision review."""

from typing import Literal

from pydantic import model_validator

from .model_primitives import NonEmptyText, Reference, StrictModel

ComponentIdentityField = Literal["value", "footprint", "part_id", "symbol", "dnp"]


class NativeComponentIdentity(StrictModel):
    value: NonEmptyText
    footprint: str
    part_id: NonEmptyText | None = None
    symbol: NonEmptyText | None = None
    dnp: bool


class DesignLintComponentIdentityChange(StrictModel):
    reference: Reference
    kind: Literal["COMPONENT_ADDED", "COMPONENT_REMOVED", "IDENTITY_CHANGED"]
    fields_changed: tuple[ComponentIdentityField, ...] = ()
    baseline: NativeComponentIdentity | None = None
    current: NativeComponentIdentity | None = None

    @model_validator(mode="after")
    def sides_match_change(self) -> "DesignLintComponentIdentityChange":
        if self.kind == "COMPONENT_ADDED":
            valid = self.baseline is None and self.current is not None and not self.fields_changed
        elif self.kind == "COMPONENT_REMOVED":
            valid = self.baseline is not None and self.current is None and not self.fields_changed
        else:
            if self.baseline is None or self.current is None:
                raise ValueError("Identity changes require both component records")
            expected = tuple(
                field
                for field in ("value", "footprint", "part_id", "symbol", "dnp")
                if getattr(self.baseline, field) != getattr(self.current, field)
                and (field != "symbol" or (self.baseline.symbol and self.current.symbol))
            )
            valid = bool(expected) and self.fields_changed == expected
        if not valid:
            raise ValueError("Component identity change must match retained evidence")
        return self
