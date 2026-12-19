"""Typed extraction of the KiCad project settings used by PCB DRC review."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ConfigDict, model_validator

from .contracts import parse_model_text, read_regular_bytes, repo_path
from .evidence import digest, digest_bytes
from .pcb_drc_measurements import distance_nanometers
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory

CORE_DRC_CHECK_IDS = frozenset(
    {
        "clearance",
        "copper_edge_clearance",
        "shorting_items",
        "tracks_crossing",
        "unconnected_items",
    }
)
DFM_ERROR_DEFAULT_DRC_CHECK_IDS = frozenset(
    {
        "annular_width",
        "courtyards_overlap",
        "drill_out_of_range",
        "hole_clearance",
        "hole_to_hole",
        "invalid_outline",
        "malformed_courtyard",
        "microvia_drill_out_of_range",
        "solder_mask_bridge",
        "track_angle",
        "track_on_post_machined_layer",
        "track_segment_length",
        "track_width",
        "via_diameter",
    }
)
SIGNAL_INTEGRITY_ERROR_DEFAULT_DRC_CHECK_IDS = frozenset(
    {
        "diff_pair_gap_out_of_range",
        "diff_pair_uncoupled_length_too_long",
        "length_out_of_range",
        "skew_out_of_range",
        "too_many_vias",
    }
)
ELECTRICAL_ERROR_DEFAULT_DRC_CHECK_IDS = frozenset({"creepage", "starved_thermal"})
MISCELLANEOUS_ERROR_DEFAULT_DRC_CHECK_IDS = frozenset(
    {
        "footprint",
        "item_on_disabled_layer",
        "items_not_allowed",
        "npth_inside_courtyard",
        "pth_inside_courtyard",
        "text_on_edge_cuts",
        "through_hole_pad_without_hole",
        "unresolved_variable",
        "zones_intersect",
    }
)
WARNING_DEFAULT_DRC_CHECK_IDS = frozenset(
    {
        "connection_width",
        "copper_sliver",
        "duplicate_footprints",
        "extra_footprint",
        "hole_to_hole",
        "holes_co_located",
        "isolated_copper",
        "lib_footprint_issues",
        "lib_footprint_mismatch",
        "missing_footprint",
        "missing_tuning_profile",
        "mirrored_text_on_front_layer",
        "net_conflict",
        "nonmirrored_text_on_back_layer",
        "padstack",
        "schematic_fields_parity",
        "schematic_parity",
        "silk_edge_clearance",
        "silk_overlap",
        "silk_over_copper",
        "text_height",
        "text_thickness",
        "track_dangling",
        "via_dangling",
    }
)
SUPPORTED_DRC_EXCLUSION_SCHEMA_VERSION = 2


@dataclass(frozen=True, slots=True)
class PcbDrcCheckSeverity:
    """One explicit KiCad check severity parsed from project settings."""

    check_id: str
    configured_severity: str


@dataclass(frozen=True, slots=True)
class SourceBoundPcbDrcProjectSettings:
    """Current, source-hashed KiCad project settings used by PCB lint rules."""

    project_path: str
    source_sha256: str
    kicad_version: str
    document: str

    def __post_init__(self) -> None:
        if digest_bytes(self.document.encode("utf-8")) != self.source_sha256:
            raise ValueError("PCB DRC project document differs from its source digest")


class _PcbDesignSettingsMeta(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    version: int | None = None


class _PcbDesignSettingsRules(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    min_through_hole_diameter: int | float | None = None
    min_clearance: int | float | None = None
    min_hole_clearance: int | float | None = None
    min_hole_to_hole: int | float | None = None
    min_track_width: int | float | None = None
    min_microvia_drill: int | float | None = None
    min_via_diameter: int | float | None = None
    min_via_annular_width: int | float | None = None
    min_copper_edge_clearance: int | float | None = None
    min_connection: int | float | None = None
    min_resolved_spokes: int | None = None
    min_text_height: int | float | None = None
    min_text_thickness: int | float | None = None

    @model_validator(mode="after")
    def explicit_floors_are_numeric(self) -> _PcbDesignSettingsRules:
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("Explicit KiCad DRC numeric floors cannot be null")
        return self


class _PcbDesignSettings(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    meta: _PcbDesignSettingsMeta | None = None
    rule_severities: dict[str, str] | None = None
    drc_exclusions: list[str | tuple[str, ...]] | None = None
    rules: _PcbDesignSettingsRules | None = None


class _PcbProjectBoard(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    design_settings: _PcbDesignSettings | None = None


class _PcbProjectSettings(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    board: _PcbProjectBoard | None = None


def _configured_drc_check_severities(
    document: str, check_ids: frozenset[str]
) -> tuple[PcbDrcCheckSeverity, ...]:
    project = parse_model_text(document, _PcbProjectSettings)
    if project.board is None or project.board.design_settings is None:
        return ()
    severities = project.board.design_settings.rule_severities or {}
    return tuple(
        PcbDrcCheckSeverity(check_id, severity)
        for check_id in sorted(check_ids)
        if (severity := severities.get(check_id)) is not None
    )


def configured_core_drc_check_severities(document: str) -> tuple[PcbDrcCheckSeverity, ...]:
    """Return explicit severities for the bounded core electrical DRC checks."""
    return _configured_drc_check_severities(document, CORE_DRC_CHECK_IDS)


def source_bound_pcb_drc_project_settings(
    root: Path,
    config: ProjectConfig,
    source_hashes: SourceHashInventory,
) -> SourceBoundPcbDrcProjectSettings | None:
    """Read the current KiCad project file only when it is in the hashed source inventory."""
    if config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return None
    root = root.resolve()
    relative = str(config.project)
    settings_file = repo_path(root, relative)
    expected_hash = source_hashes.get(relative)
    if not settings_file.exists():
        if expected_hash is not None:
            raise ValueError("Source-bound KiCad project settings disappeared during inspection")
        return None
    if not settings_file.is_file():
        raise ValueError("KiCad project settings path is not a regular file")
    if expected_hash is None:
        raise ValueError("KiCad project settings are outside source-bound project inputs")
    if digest(settings_file) != expected_hash:
        raise ValueError("KiCad project settings differ from source-bound project inputs")
    try:
        content, _ = read_regular_bytes(settings_file)
        if digest_bytes(content) != expected_hash:
            raise ValueError("KiCad project settings changed during design-lint inspection")
        document = content.decode("utf-8")
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"{relative}: could not read KiCad project settings: {exc}") from exc
    if digest(settings_file) != expected_hash:
        raise ValueError("KiCad project settings changed during design-lint inspection")
    return SourceBoundPcbDrcProjectSettings(
        project_path=relative,
        source_sha256=expected_hash,
        kicad_version=config.kicad_version,
        document=document,
    )


def _configured_minimum_measure_nm(
    document: str, setting_name: str, description: str
) -> int | None:
    """Return one explicitly configured KiCad distance floor in integer nanometers."""
    settings = parse_model_text(document, _PcbProjectSettings)
    if settings.board is None or settings.board.design_settings is None:
        return None
    rules = settings.board.design_settings.rules
    if rules is None:
        return None
    value = getattr(rules, setting_name)
    if value is None:
        return None
    return distance_nanometers(value, description)


def configured_minimum_plated_hole_drill_nm(document: str) -> int | None:
    """Return the explicitly configured KiCad plated-hole minimum in integer nanometers."""
    return _configured_minimum_measure_nm(
        document, "min_through_hole_diameter", "KiCad minimum plated-hole drill"
    )


def configured_minimum_track_width_nm(document: str) -> int | None:
    """Return the explicitly configured KiCad board-wide track-width floor in nanometers."""
    return _configured_minimum_measure_nm(document, "min_track_width", "KiCad minimum track width")


def configured_minimum_clearance_nm(document: str) -> int | None:
    """Return the explicitly configured KiCad board-wide clearance floor in integer nanometers."""
    return _configured_minimum_measure_nm(document, "min_clearance", "KiCad minimum clearance")


def configured_minimum_copper_hole_clearance_nm(document: str) -> int | None:
    """Return the explicit KiCad copper-to-hole floor in integer nanometers."""
    return _configured_minimum_measure_nm(
        document, "min_hole_clearance", "KiCad minimum copper-to-hole clearance"
    )


def configured_minimum_hole_to_hole_clearance_nm(document: str) -> int | None:
    """Return the explicit KiCad mechanically drilled hole-to-hole floor in nanometers."""
    return _configured_minimum_measure_nm(
        document, "min_hole_to_hole", "KiCad minimum hole-to-hole clearance"
    )


def configured_minimum_copper_edge_clearance_nm(document: str) -> int | None:
    """Return the explicit KiCad copper-to-edge floor in integer nanometers."""
    return _configured_minimum_measure_nm(
        document, "min_copper_edge_clearance", "KiCad minimum copper-to-edge clearance"
    )


def configured_minimum_connection_width_nm(document: str) -> int | None:
    """Return the explicit board-wide copper connection width in nanometers."""
    return _configured_minimum_measure_nm(
        document, "min_connection", "KiCad minimum connection width"
    )


def configured_minimum_resolved_spokes(document: str) -> int | None:
    """Read the explicit board-wide thermal relief spoke count."""
    settings = parse_model_text(document, _PcbProjectSettings)
    if settings.board is None or settings.board.design_settings is None:
        return None
    rules = settings.board.design_settings.rules
    if rules is None or rules.min_resolved_spokes is None:
        return None
    if not 0 <= rules.min_resolved_spokes <= 99:
        raise ValueError("KiCad minimum resolved spokes must be between 0 and 99")
    return rules.min_resolved_spokes


def configured_minimum_text_height_nm(document: str) -> int | None:
    """Return the explicitly configured KiCad minimum silkscreen text height."""
    return _configured_minimum_measure_nm(
        document, "min_text_height", "KiCad minimum silkscreen text height"
    )


def configured_minimum_text_thickness_nm(document: str) -> int | None:
    """Return the explicitly configured KiCad minimum text-stroke thickness."""
    return _configured_minimum_measure_nm(
        document, "min_text_thickness", "KiCad minimum text thickness"
    )


def configured_minimum_microvia_drill_nm(document: str) -> int | None:
    """Return the explicitly configured KiCad microvia minimum in integer nanometers."""
    return _configured_minimum_measure_nm(
        document, "min_microvia_drill", "KiCad minimum microvia drill"
    )


def configured_minimum_via_diameter_nm(document: str) -> int | None:
    """Return the explicitly configured KiCad minimum via diameter in integer nanometers."""
    return _configured_minimum_measure_nm(
        document, "min_via_diameter", "KiCad minimum via diameter"
    )


def configured_minimum_via_annular_width_nm(document: str) -> int | None:
    """Return the explicitly configured KiCad via annular-width floor in integer nanometers."""
    return _configured_minimum_measure_nm(
        document, "min_via_annular_width", "KiCad minimum via annular width"
    )


def configured_dfm_drc_check_severities(document: str) -> tuple[PcbDrcCheckSeverity, ...]:
    """Return explicit severities for documented Error-default DFM checks."""
    return _configured_drc_check_severities(document, DFM_ERROR_DEFAULT_DRC_CHECK_IDS)


def configured_signal_integrity_drc_check_severities(
    document: str,
) -> tuple[PcbDrcCheckSeverity, ...]:
    """Return explicit severities for documented Error-default signal-integrity checks."""
    return _configured_drc_check_severities(document, SIGNAL_INTEGRITY_ERROR_DEFAULT_DRC_CHECK_IDS)


def configured_electrical_drc_check_severities(
    document: str,
) -> tuple[PcbDrcCheckSeverity, ...]:
    """Return explicit severities for bounded Error-default electrical DRC checks."""
    return _configured_drc_check_severities(document, ELECTRICAL_ERROR_DEFAULT_DRC_CHECK_IDS)


def configured_miscellaneous_drc_check_severities(
    document: str,
) -> tuple[PcbDrcCheckSeverity, ...]:
    """Return severities for bounded Error-default miscellaneous DRC checks."""
    return _configured_drc_check_severities(document, MISCELLANEOUS_ERROR_DEFAULT_DRC_CHECK_IDS)


def configured_warning_default_drc_check_severities(
    document: str,
) -> tuple[PcbDrcCheckSeverity, ...]:
    """Return explicit severities for reviewed KiCad 10.0 Warning-default checks."""
    return _configured_drc_check_severities(document, WARNING_DEFAULT_DRC_CHECK_IDS)


def ignored_core_drc_check_ids(document: str) -> tuple[str, ...]:
    """Return supported core DRC checks explicitly set to ``ignore``."""
    return tuple(
        check.check_id
        for check in configured_core_drc_check_severities(document)
        if check.configured_severity == "ignore"
    )


@dataclass(frozen=True, slots=True)
class PcbDrcExclusion:
    """One serialized KiCad PCB DRC exclusion and its optional review comment."""

    marker: str
    comment: str


def pcb_drc_exclusions(document: str) -> tuple[PcbDrcExclusion, ...]:
    """Read KiCad 10.0 project exclusions from strings or marker/comment pairs."""
    project = parse_model_text(document, _PcbProjectSettings)
    if project.board is None or project.board.design_settings is None:
        return ()
    settings = project.board.design_settings
    if (
        settings.meta is not None
        and settings.meta.version is not None
        and settings.meta.version != SUPPORTED_DRC_EXCLUSION_SCHEMA_VERSION
    ):
        raise ValueError(
            f"PCB DRC exclusion settings schema version is not supported: {settings.meta.version}"
        )
    records = settings.drc_exclusions or []
    exclusions: list[PcbDrcExclusion] = []
    seen_markers: set[str] = set()
    for record in records:
        exclusion_record: str | tuple[str, ...] = record
        if isinstance(exclusion_record, str):
            marker, comment = exclusion_record, ""
        else:
            if not exclusion_record:
                raise ValueError("PCB DRC exclusion marker/comment pair is empty")
            if len(exclusion_record) > 2:
                raise ValueError(
                    "PCB DRC exclusion must contain only a marker and optional comment"
                )
            marker, comment = (*exclusion_record, "")[:2]
        if not marker or not marker.partition("|")[0]:
            raise ValueError("PCB DRC exclusion marker is empty or missing its rule key")
        if marker in seen_markers:
            raise ValueError("PCB DRC exclusion markers must be unique")
        seen_markers.add(marker)
        exclusions.append(PcbDrcExclusion(marker=marker, comment=comment))
    return tuple(sorted(exclusions, key=lambda exclusion: (exclusion.marker, exclusion.comment)))
