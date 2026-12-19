"""Read explicit KiCad routing presets without resolving inherited defaults."""

from pydantic import BaseModel, ConfigDict

from .contracts import parse_model_text


class _DesignSettings(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    track_widths: list[int | float] | None = None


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
