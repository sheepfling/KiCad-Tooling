"""Strict parsers for the supported Gerber and IPC-D-356 subset.

The initial geometry subset was adapted from studio-edul's MIT-licensed
``gerber_check.py`` (commit 62921624db3dffdb0afa097f6b270f68acde3c4d).
Unsupported constructs fail closed instead of being approximated silently.
"""

from __future__ import annotations

import re
from pathlib import Path

from .fabrication_artwork_models import (
    Contact,
    GerberFeature,
    GerberLayer,
    UnsupportedFabricationFormat,
)
from .fabrication_gerber_parser import GerberParser, parse_gerber, parse_ipc356

__all__ = [
    "Contact",
    "GerberFeature",
    "GerberLayer",
    "GerberParser",
    "UnsupportedFabricationFormat",
    "classify_copper_files",
    "classify_solder_mask_files",
    "classify_solder_paste_files",
    "parse_gerber",
    "parse_ipc356",
]


def classify_copper_files(
    paths: tuple[Path, ...], copper_layers: tuple[str, ...]
) -> tuple[tuple[Path, str], ...]:
    """Match every copper Gerber to the source board's ordered copper stack."""
    if len(copper_layers) < 2:
        raise UnsupportedFabricationFormat("source board has fewer than two copper layers")
    expected = {name.casefold(): name for name in copper_layers}
    found: dict[str, Path] = {}
    for path in paths:
        head = path.read_text(encoding="utf-8", errors="replace")[:4000]
        function = re.search(r"%TF\.FileFunction,([^*]*)\*%", head)
        layer_name: str | None = None
        if function:
            fields = [field.strip().casefold() for field in function.group(1).split(",")]
            if fields and fields[0] == "copper":
                layer_number = next(
                    (
                        int(match.group(1))
                        for field in fields
                        if (match := re.fullmatch(r"l(\d+)", field))
                    ),
                    None,
                )
                if layer_number is None or not 1 <= layer_number <= len(copper_layers):
                    raise UnsupportedFabricationFormat(
                        f"unknown copper layer number in {path.name}"
                    )
                layer_name = copper_layers[layer_number - 1]
                if layer_number == 1 and "top" not in fields:
                    raise UnsupportedFabricationFormat(
                        f"top copper function mismatch in {path.name}"
                    )
                if layer_number == len(copper_layers) and not ({"bot", "bottom"} & set(fields)):
                    raise UnsupportedFabricationFormat(
                        f"bottom copper function mismatch in {path.name}"
                    )
                if 1 < layer_number < len(copper_layers) and (
                    {"top", "bot", "bottom"} & set(fields)
                ):
                    raise UnsupportedFabricationFormat(
                        f"inner copper function mismatch in {path.name}"
                    )
        else:
            name = path.name.casefold()
            normalized = re.sub(r"[_-]", ".", name)
            for key, source_name in expected.items():
                if re.search(rf"(?:^|[._]){re.escape(key)}(?:[._]|$)", normalized):
                    if layer_name is not None:
                        raise UnsupportedFabricationFormat(f"ambiguous copper layer in {path.name}")
                    layer_name = source_name
        if layer_name is None:
            continue
        key = layer_name.casefold()
        if key in found:
            raise UnsupportedFabricationFormat(f"multiple Gerbers for {layer_name}")
        found[key] = path
    if set(found) != set(expected):
        raise UnsupportedFabricationFormat(
            "fabrication connectivity requires one Gerber for every source copper layer"
        )
    return tuple((found[name.casefold()], name) for name in copper_layers)


def classify_solder_mask_files(
    paths: tuple[Path, ...], mask_layers: tuple[str, ...]
) -> tuple[tuple[Path, str], ...]:
    """Match required solder-mask Gerbers by their declared layer function."""
    expected = {name.casefold(): name for name in mask_layers}
    found: dict[str, Path] = {}
    for path in paths:
        head = path.read_text(encoding="utf-8", errors="replace")[:4000]
        function = re.search(r"%TF\.FileFunction,([^*]*)\*%", head)
        if function is None:
            continue
        fields = tuple(field.strip().casefold() for field in function.group(1).split(","))
        if not fields or fields[0] != "soldermask":
            continue
        side_fields = set(fields[1:])
        if "top" in side_fields and not ({"bot", "bottom"} & side_fields):
            layer_name = "F.Mask"
        elif {"bot", "bottom"} & side_fields and "top" not in side_fields:
            layer_name = "B.Mask"
        else:
            raise UnsupportedFabricationFormat(f"ambiguous solder-mask FileFunction in {path.name}")
        polarity = re.search(r"%TF\.FilePolarity,([^*]*)\*%", head)
        if polarity is None or polarity.group(1).strip().casefold() != "negative":
            raise UnsupportedFabricationFormat(
                f"solder-mask Gerber is not explicitly negative polarity in {path.name}"
            )
        key = layer_name.casefold()
        if key in found:
            raise UnsupportedFabricationFormat(f"multiple Gerbers for {layer_name}")
        if key in expected:
            found[key] = path
    if set(found) != set(expected):
        missing = tuple(expected[key] for key in expected.keys() - found.keys())
        raise UnsupportedFabricationFormat(
            "solder-mask coverage requires one negative-polarity Gerber for each source layer: "
            + ", ".join(sorted(missing))
        )
    return tuple((found[layer.casefold()], layer) for layer in mask_layers)


def classify_solder_paste_files(
    paths: tuple[Path, ...], paste_layers: tuple[str, ...]
) -> tuple[tuple[Path, str], ...]:
    """Match required positive-polarity solder-paste Gerbers by FileFunction."""
    expected = {name.casefold(): name for name in paste_layers}
    found: dict[str, Path] = {}
    for path in paths:
        head = path.read_text(encoding="utf-8", errors="replace")[:4000]
        function = re.search(r"%TF\.FileFunction,([^*]*)\*%", head)
        if function is None:
            continue
        fields = tuple(field.strip().casefold() for field in function.group(1).split(","))
        if not fields or fields[0] != "paste":
            continue
        side_fields = set(fields[1:])
        if "top" in side_fields and not ({"bot", "bottom"} & side_fields):
            layer_name = "F.Paste"
        elif {"bot", "bottom"} & side_fields and "top" not in side_fields:
            layer_name = "B.Paste"
        else:
            raise UnsupportedFabricationFormat(
                f"ambiguous solder-paste FileFunction in {path.name}"
            )
        polarity = re.search(r"%TF\.FilePolarity,([^*]*)\*%", head)
        if polarity is None or polarity.group(1).strip().casefold() != "positive":
            raise UnsupportedFabricationFormat(
                f"solder-paste Gerber is not explicitly positive polarity in {path.name}"
            )
        key = layer_name.casefold()
        if key in found:
            raise UnsupportedFabricationFormat(f"multiple Gerbers for {layer_name}")
        if key in expected:
            found[key] = path
    if set(found) != set(expected):
        missing = tuple(expected[key] for key in expected.keys() - found.keys())
        raise UnsupportedFabricationFormat(
            "solder-paste coverage requires one positive-polarity Gerber for each source layer: "
            + ", ".join(sorted(missing))
        )
    return tuple((found[layer.casefold()], layer) for layer in paste_layers)
