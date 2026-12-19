"""Inspect explicit KiCad project net-class references without evaluating patterns."""

from dataclasses import dataclass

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


class _Pattern(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    pattern: str
    netclass: str


class _NetSettings(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    classes: list[PcbNetclassDefinition] | None = None
    netclass_assignments: dict[str, list[str]] | None = None
    netclass_patterns: list[_Pattern] | None = None


class _Project(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)
    net_settings: _NetSettings | None = None


@dataclass(frozen=True, slots=True, order=True)
class UndefinedNetclassReference:
    """One explicit assignment or pattern referring to an undeclared class."""

    kind: str
    selector: str
    netclass: str


def pcb_netclass_definitions(document: str) -> tuple[PcbNetclassDefinition, ...]:
    """Return unique explicit class definitions in stable name order."""
    settings = parse_model_text(document, _Project).net_settings
    return _definitions(settings)


def _definitions(settings: _NetSettings | None) -> tuple[PcbNetclassDefinition, ...]:
    classes = () if settings is None else tuple(settings.classes or ())
    names = {item.name for item in classes}
    if len(names) != len(classes) or any(not name.strip() for name in names):
        raise ValueError("Native net-class definitions must have unique nonempty names")
    return tuple(sorted(classes, key=lambda item: item.name))


def undefined_netclass_references(document: str) -> tuple[UndefinedNetclassReference, ...]:
    """Find exact missing class names in the explicit project inventory."""
    settings = parse_model_text(document, _Project).net_settings
    if settings is None or settings.classes is None:
        return ()
    names = {item.name for item in _definitions(settings)}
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
