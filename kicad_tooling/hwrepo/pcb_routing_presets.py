"""Read explicit KiCad routing presets without resolving inherited defaults."""

from pydantic import BaseModel, ConfigDict

from .contracts import parse_model_text


class _ViaPreset(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    diameter: int | float
    drill: int | float


class _DiffPairPreset(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    width: int | float
    gap: int | float | None = None
    via_gap: int | float | None = None


class _DesignSettings(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    track_widths: list[int | float] | None = None
    via_dimensions: list[_ViaPreset] | None = None
    diff_pair_dimensions: list[_DiffPairPreset] | None = None


class _Board(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    design_settings: _DesignSettings | None = None


class _Project(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    board: _Board | None = None


def explicit_track_width_presets(document: str) -> tuple[int | float, ...]:
    """Return configured widths in source order, or an empty absent inventory."""
    project = parse_model_text(document, _Project)
    if project.board is None or project.board.design_settings is None:
        return ()
    return tuple(project.board.design_settings.track_widths or ())


def explicit_via_presets(document: str) -> tuple[tuple[int | float, int | float], ...]:
    """Return configured diameter and drill pairs in source order."""
    project = parse_model_text(document, _Project)
    if project.board is None or project.board.design_settings is None:
        return ()
    return tuple(
        (item.diameter, item.drill) for item in project.board.design_settings.via_dimensions or ()
    )


def explicit_diff_pair_width_presets(document: str) -> tuple[int | float, ...]:
    """Return explicit differential-pair widths in source order."""
    project = parse_model_text(document, _Project)
    if project.board is None or project.board.design_settings is None:
        return ()
    return tuple(item.width for item in project.board.design_settings.diff_pair_dimensions or ())
