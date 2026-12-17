"""Review suppressed core ERC checks in source-bound KiCad project settings."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, ConfigDict

from .contracts import parse_model_text
from .design_lint_types import Candidate
from .project_models import ProjectConfig
from .schematic_erc_settings import source_bound_erc_settings
from .source_state_models import SourceHashInventory

CORE_ERC_CHECK_IDS = frozenset({"pin_not_connected", "pin_not_driven", "power_pin_not_driven"})
EXTENDED_CHECK_VERSIONS = frozenset({"10.0.0", "10.0.5"})
EXTENDED_WARNING_CHECKS = frozenset(
    {
        "label_dangling",
        "wire_dangling",
        "unresolved_variable",
        "hier_label_mismatch",
        "bus_to_net_conflict",
    }
)
EXTENDED_IGNORED_CHECKS = frozenset(
    {
        "pin_to_pin",
        "no_connect_connected",
        "unconnected_wire_endpoint",
        "label_dangling",
        "no_connect_dangling",
        "multiple_net_names",
        "wire_dangling",
        "unresolved_variable",
        "hier_label_mismatch",
        "ground_pin_not_ground",
        "net_not_bus_member",
        "bus_to_net_conflict",
    }
)


class _SettingsModel(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)


class _ErcSettings(_SettingsModel):
    rule_severities: dict[str, str] | None = None


class _ProjectSettings(_SettingsModel):
    erc: _ErcSettings | None = None


def ignored_core_erc_check_candidates(
    root: Path, config: ProjectConfig, source_hashes: SourceHashInventory
) -> tuple[Candidate, ...]:
    """Prompt for explicitly ignored core ERC checks in the current project source."""
    return _core_erc_severity_candidates(root, config, source_hashes, severity="ignore")


def warning_core_erc_check_candidates(
    root: Path, config: ProjectConfig, source_hashes: SourceHashInventory
) -> tuple[Candidate, ...]:
    """Prompt for core ERC checks downgraded to Warning."""
    return _core_erc_severity_candidates(root, config, source_hashes, severity="warning")


def _core_erc_severity_candidates(
    root: Path, config: ProjectConfig, source_hashes: SourceHashInventory, *, severity: str
) -> tuple[Candidate, ...]:
    source = source_bound_erc_settings(root, config, source_hashes)
    if source is None:
        return ()
    relative, expected = source.path, source.sha256
    settings = parse_model_text(source.document, _ProjectSettings)
    severities = settings.erc.rule_severities if settings.erc else None
    return tuple(
        Candidate(
            rule_id=(
                "schematic.core_erc_check_ignored"
                if severity == "ignore"
                else "schematic.core_erc_check_warning"
            ),
            subject=f"{relative}#erc/rule_severities/{check}",
            message=f"Core native ERC check {check!r} is configured as {severity}. Review this setting.",
            evidence={
                "source_path": (relative,),
                "source_sha256": (expected,),
                "kicad_version": (config.kicad_version,),
                "check_id": (check,),
                "configured_severity": (severity,),
            },
        )
        for check in sorted(CORE_ERC_CHECK_IDS | _extended_checks(severity, config.kicad_version))
        if severities and severities.get(check) == severity
    )


def _extended_checks(severity: str, version: str) -> frozenset[str]:
    if version not in EXTENDED_CHECK_VERSIONS:
        return frozenset()
    if severity == "ignore":
        return EXTENDED_IGNORED_CHECKS
    if severity == "warning":
        return EXTENDED_WARNING_CHECKS
    return frozenset()
