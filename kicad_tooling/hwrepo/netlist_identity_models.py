"""Product/netlist identity comparison result contracts."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal, NewType, TypeAlias

from .model_primitives import Identifier, NonEmptyText, Reference, StrictModel

NetlistFieldName = NewType("NetlistFieldName", str)
NetlistComponentFields: TypeAlias = Mapping[NetlistFieldName, str]
NetlistComponentIndex: TypeAlias = Mapping[Reference, NetlistComponentFields]
NetlistComponentIndexBuilder: TypeAlias = dict[Reference, dict[NetlistFieldName, str]]


class NetlistIdentityReport(StrictModel):
    status: Literal["PASS", "NOT_APPLICABLE"]
    assemblies: tuple[Identifier, ...] = ()
    components: int = 0
    reason: NonEmptyText | None = None
