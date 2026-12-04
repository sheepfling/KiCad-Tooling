"""Source-to-Gerber coverage checks for component-pad solder-paste apertures."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .fabrication_artwork_models import GerberLayer
from .fabrication_contact_aperture_geometry import feature_contains_center
from .fabrication_contact_source import SourceComponentPad

PasteLayer = Literal["F.Paste", "B.Paste"]


@dataclass(frozen=True, slots=True)
class SourcePasteOpeningRequirement:
    """One source pad center expected to have a paste aperture on a declared layer."""

    contact: str
    net: str | None
    x_nm: int
    y_nm: int
    layer: PasteLayer
    reference: str | None = None
    pad_number: str | None = None


@dataclass(frozen=True, slots=True)
class UnreviewedSourcePastePad:
    """A pad whose explicit paste-layer scope cannot be checked conservatively."""

    contact: str
    reason: str


@dataclass(frozen=True, slots=True)
class SourcePasteAssessment:
    """Supported paste-center checks and layers required from fabrication output."""

    requirements: tuple[SourcePasteOpeningRequirement, ...]
    unreviewed: tuple[UnreviewedSourcePastePad, ...]
    required_layers: tuple[PasteLayer, ...]


@dataclass(frozen=True, slots=True)
class MissingSourcePasteOpening:
    """One source pad center without a corresponding paste-aperture feature."""

    requirement: SourcePasteOpeningRequirement


def source_paste_assessment(pads: tuple[SourceComponentPad, ...]) -> SourcePasteAssessment:
    """Select explicit paste-layer assignments; custom padstacks remain unreviewed."""
    requirements: list[SourcePasteOpeningRequirement] = []
    unreviewed: list[UnreviewedSourcePastePad] = []
    required_layers: set[PasteLayer] = set()
    for pad in pads:
        contact = f"{pad.reference}-{pad.number}"
        if not pad.paste_layers_known:
            unreviewed.append(UnreviewedSourcePastePad(contact, "paste_layers_unresolved"))
            continue
        if not pad.paste_layers:
            continue
        required_layers.update(pad.paste_layers)
        if pad.has_custom_padstack:
            unreviewed.append(UnreviewedSourcePastePad(contact, "custom_padstack"))
            continue
        requirements.extend(
            SourcePasteOpeningRequirement(
                contact,
                pad.net_name,
                pad.x_nm,
                -pad.y_nm,
                layer,
                reference=pad.reference,
                pad_number=pad.number,
            )
            for layer in pad.paste_layers
        )
    return SourcePasteAssessment(
        requirements=tuple(
            sorted(
                requirements,
                key=lambda item: (
                    item.contact.casefold(),
                    item.contact,
                    item.layer,
                    item.x_nm,
                    item.y_nm,
                ),
            )
        ),
        unreviewed=tuple(
            sorted(
                unreviewed, key=lambda item: (item.contact.casefold(), item.contact, item.reason)
            )
        ),
        required_layers=tuple(
            layer for layer in ("F.Paste", "B.Paste") if layer in required_layers
        ),
    )


def missing_source_paste_openings(
    layers: tuple[GerberLayer, ...], requirements: tuple[SourcePasteOpeningRequirement, ...]
) -> tuple[MissingSourcePasteOpening, ...]:
    """Find source pad centers missing from positive-polarity paste output."""
    by_layer = {layer.layer.casefold(): layer for layer in layers}
    missing: list[MissingSourcePasteOpening] = []
    for requirement in requirements:
        layer = by_layer.get(requirement.layer.casefold())
        if layer is None or not any(
            feature_contains_center(feature, requirement.x_nm, requirement.y_nm)
            for feature in layer.features
        ):
            missing.append(MissingSourcePasteOpening(requirement))
    return tuple(missing)
