"""Inspect explicit KiCad project net-class references without evaluating patterns."""

from dataclasses import dataclass
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict

from .contracts import parse_model_text


class PcbNetclassDefinition(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    name: str
    track_width: int | float | None = None
    clearance: int | float | None = None
    diff_pair_width: int | float | None = None
    via_diameter: int | float | None = None
    via_drill: int | float | None = None
    microvia_diameter: int | float | None = None
    microvia_drill: int | float | None = None


class _ClassIdentity(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    name: str


class _Pattern(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    pattern: str
    netclass: str


class _DefinitionSettings(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    classes: list[PcbNetclassDefinition] | None = None


class _ViaDefinition(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    name: str
    via_diameter: int | float | None = None
    via_drill: int | float | None = None


class _ViaSettings(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    classes: list[_ViaDefinition] | None = None


class _MicroviaDefinition(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    name: str
    microvia_diameter: int | float | None = None
    microvia_drill: int | float | None = None


class _MicroviaSettings(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    classes: list[_MicroviaDefinition] | None = None


class _MicroviaDiameterDefinition(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    name: str
    microvia_diameter: int | float | None = None


class _MicroviaDiameterSettings(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    classes: list[_MicroviaDiameterDefinition] | None = None


class _DiffPairWidthDefinition(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    name: str
    diff_pair_width: int | float | None = None


class _DiffPairWidthSettings(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    classes: list[_DiffPairWidthDefinition] | None = None


class _ClearanceDefinition(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    name: str
    clearance: int | float | None = None


class _ClearanceSettings(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    classes: list[_ClearanceDefinition] | None = None


class _TrackWidthDefinition(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    name: str
    track_width: int | float | None = None


class _TrackWidthSettings(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    classes: list[_TrackWidthDefinition] | None = None


class _DiffPairViaGapDefinition(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    name: str
    diff_pair_via_gap: int | float | None = None


class _DiffPairViaGapSettings(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    classes: list[_DiffPairViaGapDefinition] | None = None


class _DiffPairGapDefinition(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    name: str
    diff_pair_gap: int | float | None = None


class _DiffPairGapSettings(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    classes: list[_DiffPairGapDefinition] | None = None


class _AssignmentSettings(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    netclass_assignments: dict[str, list[str]] | None = None


class _NetSettings(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    classes: list[_ClassIdentity] | None = None
    netclass_assignments: dict[str, list[str]] | None = None
    netclass_patterns: list[_Pattern] | None = None


_Settings = TypeVar("_Settings", bound=BaseModel)


class _Project(BaseModel, Generic[_Settings]):
    model_config = ConfigDict(extra="ignore", strict=True)
    net_settings: _Settings | None = None


@dataclass(frozen=True, slots=True, order=True)
class UndefinedNetclassReference:
    """One explicit assignment or pattern referring to an undeclared class."""

    kind: str
    selector: str
    netclass: str


def pcb_netclass_definitions(document: str) -> tuple[PcbNetclassDefinition, ...]:
    """Return unique explicit class definitions in stable name order."""
    settings = parse_model_text(document, _Project[_DefinitionSettings]).net_settings
    return _definitions(None if settings is None else settings.classes)


def _definitions(
    definitions: list[PcbNetclassDefinition] | None,
) -> tuple[PcbNetclassDefinition, ...]:
    classes = tuple(definitions or ())
    _unique_names(tuple(item.name for item in classes))
    return tuple(sorted(classes, key=lambda item: item.name))


def _unique_names(names: tuple[str, ...]) -> set[str]:
    unique = set(names)
    if len(unique) != len(names) or any(not name.strip() for name in unique):
        raise ValueError("Native net-class definitions must have unique nonempty names")
    return unique


def undefined_netclass_references(document: str) -> tuple[UndefinedNetclassReference, ...]:
    """Find exact missing class names in the explicit project inventory."""
    settings = parse_model_text(document, _Project[_NetSettings]).net_settings
    if settings is None or settings.classes is None:
        return ()
    names = _unique_names(tuple(item.name for item in settings.classes))
    # KiCad always supplies the Default class even when it is omitted from JSON.
    names.add("Default")
    references: set[UndefinedNetclassReference] = set()
    for net, classes in (settings.netclass_assignments or {}).items():
        for name in classes:
            if name not in names:
                references.add(UndefinedNetclassReference("assignment", net, name))
    for item in settings.netclass_patterns or ():
        if item.netclass not in names:
            references.add(UndefinedNetclassReference("pattern", item.pattern, item.netclass))
    return tuple(sorted(references))


def explicit_netclass_assignments(document: str) -> tuple[tuple[str, tuple[str, ...]], ...]:
    """Return exact explicit net assignments without resolving patterns."""
    settings = parse_model_text(document, _Project[_AssignmentSettings]).net_settings
    if settings is None:
        return ()
    return tuple(
        (net, tuple(sorted(set(classes))))
        for net, classes in sorted((settings.netclass_assignments or {}).items())
    )


def netclass_diff_pair_gap_defaults(document: str) -> tuple[tuple[str, int | float | None], ...]:
    """Return explicit gap defaults independently of other routing dimensions."""
    settings = parse_model_text(document, _Project[_DiffPairGapSettings]).net_settings
    classes = () if settings is None else tuple(settings.classes or ())
    _unique_names(tuple(item.name for item in classes))
    return tuple(sorted((item.name, item.diff_pair_gap) for item in classes))


def netclass_track_width_defaults(document: str) -> tuple[tuple[str, int | float | None], ...]:
    """Read track widths independently of other class dimensions."""
    settings = parse_model_text(document, _Project[_TrackWidthSettings]).net_settings
    classes = () if settings is None else tuple(settings.classes or ())
    _unique_names(tuple(item.name for item in classes))
    return tuple(sorted((item.name, item.track_width) for item in classes))


def netclass_clearance_defaults(document: str) -> tuple[tuple[str, int | float | None], ...]:
    """Read clearance independently of other class dimensions."""
    settings = parse_model_text(document, _Project[_ClearanceSettings]).net_settings
    classes = () if settings is None else tuple(settings.classes or ())
    _unique_names(tuple(item.name for item in classes))
    return tuple(sorted((item.name, item.clearance) for item in classes))


def netclass_via_defaults(
    document: str, *, micro: bool = False
) -> tuple[tuple[str, int | float | None, int | float | None], ...]:
    """Read each via family independently of other routing dimensions."""
    if micro:
        micro_settings = parse_model_text(document, _Project[_MicroviaSettings]).net_settings
        micro_classes = () if micro_settings is None else tuple(micro_settings.classes or ())
        _unique_names(tuple(item.name for item in micro_classes))
        return tuple(
            sorted(
                (item.name, item.microvia_diameter, item.microvia_drill) for item in micro_classes
            )
        )
    settings = parse_model_text(document, _Project[_ViaSettings]).net_settings
    classes = () if settings is None else tuple(settings.classes or ())
    _unique_names(tuple(item.name for item in classes))
    return tuple(sorted((item.name, item.via_diameter, item.via_drill) for item in classes))


def netclass_diff_pair_width_defaults(document: str) -> tuple[tuple[str, int | float | None], ...]:
    """Read differential-pair widths independently of other class dimensions."""
    settings = parse_model_text(document, _Project[_DiffPairWidthSettings]).net_settings
    classes = () if settings is None else tuple(settings.classes or ())
    _unique_names(tuple(item.name for item in classes))
    return tuple(sorted((item.name, item.diff_pair_width) for item in classes))


def netclass_microvia_diameter_defaults(
    document: str,
) -> tuple[tuple[str, int | float | None], ...]:
    """Read microvia diameters independently of drill and other routing dimensions."""
    settings = parse_model_text(document, _Project[_MicroviaDiameterSettings]).net_settings
    classes = () if settings is None else tuple(settings.classes or ())
    _unique_names(tuple(item.name for item in classes))
    return tuple(sorted((item.name, item.microvia_diameter) for item in classes))


def netclass_diff_pair_via_gap_defaults(
    document: str,
) -> tuple[tuple[str, int | float | None], ...]:
    """Read differential-pair via gaps independently of track gaps."""
    settings = parse_model_text(document, _Project[_DiffPairViaGapSettings]).net_settings
    classes = () if settings is None else tuple(settings.classes or ())
    _unique_names(tuple(item.name for item in classes))
    return tuple(sorted((item.name, item.diff_pair_via_gap) for item in classes))
