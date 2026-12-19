"""Read explicit KiCad routing presets without resolving inherited defaults."""

from typing import Generic, TypeVar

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


class _TrackSettings(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    track_widths: list[int | float] | None = None


class _ViaSettings(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    via_dimensions: list[_ViaPreset] | None = None


class _DiffPairGapPreset(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    gap: int | float | None = None


class _DiffPairGapSettings(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    diff_pair_dimensions: list[_DiffPairGapPreset] | None = None


class _DiffPairSettings(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    diff_pair_dimensions: list[_DiffPairPreset] | None = None


_Settings = TypeVar("_Settings", bound=BaseModel)


class _Board(BaseModel, Generic[_Settings]):
    model_config = ConfigDict(extra="ignore", strict=True)

    design_settings: _Settings | None = None


class _Project(BaseModel, Generic[_Settings]):
    model_config = ConfigDict(extra="ignore", strict=True)

    board: _Board[_Settings] | None = None


def _settings(document: str, model: type[_Settings]) -> _Settings | None:
    project = parse_model_text(document, _Project[model])
    return None if project.board is None else project.board.design_settings


def explicit_track_width_presets(document: str) -> tuple[int | float, ...]:
    """Return configured widths in source order, or an empty absent inventory."""
    settings = _settings(document, _TrackSettings)
    return () if settings is None else tuple(settings.track_widths or ())


def explicit_via_presets(document: str) -> tuple[tuple[int | float, int | float], ...]:
    """Return configured diameter and drill pairs in source order."""
    settings = _settings(document, _ViaSettings)
    return (
        ()
        if settings is None
        else tuple((item.diameter, item.drill) for item in settings.via_dimensions or ())
    )


def explicit_diff_pair_width_presets(document: str) -> tuple[int | float, ...]:
    """Return explicit differential-pair widths in source order."""
    settings = _settings(document, _DiffPairSettings)
    return (
        ()
        if settings is None
        else tuple(item.width for item in settings.diff_pair_dimensions or ())
    )


def explicit_diff_pair_gap_presets(document: str) -> tuple[int | float | None, ...]:
    """Return explicit pair gaps in source order without resolving defaults."""
    settings = _settings(document, _DiffPairGapSettings)
    return (
        () if settings is None else tuple(item.gap for item in settings.diff_pair_dimensions or ())
    )
