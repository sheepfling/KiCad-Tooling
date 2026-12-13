"""Read exact X2 Gerber file-function identity and copper layer position."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .release_fabrication_copper_regions import GerberInputError

_FILE_FUNCTION = re.compile(r"^%TF\.FileFunction,([^*]+)\*%$")


@dataclass(frozen=True, slots=True)
class GerberIdentity:
    """File-function identity used to select the supported copper stack."""

    is_copper: bool
    layer: str | None = None
    layer_index: int | None = None


def decode_gerber_ascii(content: bytes, source_name: str) -> tuple[str, ...]:
    """Decode one native X2 source snapshot without lossy text conversion."""
    try:
        return tuple(content.decode("ascii").splitlines())
    except UnicodeError as exc:
        raise GerberInputError(f"{source_name} is not ASCII Gerber text") from exc


def gerber_identity(path: Path, *, content: bytes | None = None) -> GerberIdentity:
    """Read the X2 file function; non-copper artwork is outside this analysis."""
    lines = decode_gerber_ascii(path.read_bytes() if content is None else content, path.name)
    declarations = tuple(match for line in lines if (match := _FILE_FUNCTION.fullmatch(line)))
    if len(declarations) != 1:
        raise GerberInputError(f"{path.name} needs exactly one X2 file-function declaration")
    fields = tuple(field.strip() for field in declarations[0].group(1).split(","))
    if fields[0] != "Copper":
        return GerberIdentity(is_copper=False)
    if len(fields) != 3 or not re.fullmatch(r"L[1-9]\d*", fields[1]):
        raise GerberInputError(f"{path.name} has an unsupported copper file function")
    index = int(fields[1][1:])
    suffix = fields[2]
    if suffix == "Top" and index == 1:
        layer = "F.Cu"
    elif suffix == "Bot":
        layer = "B.Cu"
    elif suffix in {"Inr", "Inner"}:
        layer = f"In{index - 1}.Cu"
    else:
        raise GerberInputError(f"{path.name} has an unsupported copper layer position")
    return GerberIdentity(is_copper=True, layer=layer, layer_index=index)
