"""Source-bound review of explicitly suppressed core schematic ERC checks."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.project_models import ProjectConfig, ProjectKind
from kicad_tooling.hwrepo.schematic_erc_severity_review import (
    ignored_core_erc_check_candidates,
    warning_core_erc_check_candidates,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.schematic_lint, pytest.mark.evidence_lint]

PROJECT = "projects/demo.kicad_pro"


def _source(root: Path, severities: dict[str, str]) -> dict[str, str]:
    path = root / PROJECT
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"erc": {"rule_severities": severities}}), encoding="utf-8")
    return {PROJECT: digest(path)}


def _config(kind: ProjectKind = ProjectKind.SCHEMATIC, version: str = "10.0.5") -> ProjectConfig:
    return cast(ProjectConfig, SimpleNamespace(kind=kind, project=PROJECT, kicad_version=version))


def test_ignored_core_checks_are_source_bound_and_sorted(tmp_path: Path) -> None:
    hashes = _source(tmp_path, {"power_pin_not_driven": "ignore", "pin_not_connected": "ignore"})
    candidates = ignored_core_erc_check_candidates(tmp_path, _config(), hashes)
    assert [item.evidence["check_id"][0] for item in candidates] == [
        "pin_not_connected",
        "power_pin_not_driven",
    ]
    assert all(item.rule_id == "schematic.core_erc_check_ignored" for item in candidates)
    assert all(item.evidence["source_sha256"] == (hashes[PROJECT],) for item in candidates)


def test_active_and_unrelated_checks_are_quiet(tmp_path: Path) -> None:
    hashes = _source(
        tmp_path,
        {
            "pin_not_connected": "error",
            "pin_not_driven": "warning",
            "simulation_model_issue": "ignore",
        },
    )
    assert not ignored_core_erc_check_candidates(tmp_path, _config(), hashes)


def test_stale_source_and_unsupported_scope(tmp_path: Path) -> None:
    hashes = _source(tmp_path, {"pin_not_connected": "ignore"})
    assert not ignored_core_erc_check_candidates(tmp_path, _config(version="9.0.0"), hashes)
    assert not ignored_core_erc_check_candidates(tmp_path, _config(ProjectKind.PCB_ONLY), hashes)
    (tmp_path / PROJECT).write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="source-bound"):
        ignored_core_erc_check_candidates(tmp_path, _config(), hashes)


def test_key_order_does_not_change_check_selection(tmp_path: Path) -> None:
    checks = {"pin_not_driven": "ignore", "power_pin_not_driven": "ignore"}
    first = _source(tmp_path, checks)
    before = ignored_core_erc_check_candidates(tmp_path, _config(), first)
    second = _source(tmp_path, dict(reversed(tuple(checks.items()))))
    after = ignored_core_erc_check_candidates(tmp_path, _config(), second)
    assert [(item.rule_id, item.subject) for item in before] == [
        (item.rule_id, item.subject) for item in after
    ]


def test_warning_downgrade_is_distinct_from_ignore(tmp_path: Path) -> None:
    hashes = _source(tmp_path, {"pin_not_connected": "warning", "power_pin_not_driven": "ignore"})
    (warning,) = warning_core_erc_check_candidates(tmp_path, _config(), hashes)
    (ignored,) = ignored_core_erc_check_candidates(tmp_path, _config(), hashes)
    assert warning.rule_id == "schematic.core_erc_check_warning"
    assert warning.evidence["check_id"] == ("pin_not_connected",)
    assert warning.evidence["configured_severity"] == ("warning",)
    assert warning.evidence["source_sha256"] == (hashes["projects/demo.kicad_pro"],)
    assert ignored.rule_id == "schematic.core_erc_check_ignored"


def test_error_and_unrelated_warning_do_not_trigger_downgrade(tmp_path: Path) -> None:
    hashes = _source(tmp_path, {"pin_not_driven": "error", "simulation_model_issue": "warning"})
    assert not warning_core_erc_check_candidates(tmp_path, _config(), hashes)


def test_warning_selection_is_independent_of_setting_order(tmp_path: Path) -> None:
    settings = {"pin_not_driven": "warning", "power_pin_not_driven": "warning"}
    first = _source(tmp_path, settings)
    before = warning_core_erc_check_candidates(tmp_path, _config(), first)
    second = _source(tmp_path, dict(reversed(tuple(settings.items()))))
    after = warning_core_erc_check_candidates(tmp_path, _config(), second)
    assert [item.subject for item in before] == [item.subject for item in after]


@pytest.mark.parametrize("version", ["10.0.0", "10.0.5"])
def test_global_pin_conflict_ignore_is_reviewed(tmp_path: Path, version: str) -> None:
    hashes = _source(tmp_path, {"pin_to_pin": "ignore"})
    (candidate,) = ignored_core_erc_check_candidates(tmp_path, _config(version=version), hashes)
    assert candidate.evidence["check_id"] == ("pin_to_pin",)
    assert candidate.evidence["source_sha256"] == (hashes[PROJECT],)
    assert not warning_core_erc_check_candidates(tmp_path, _config(version=version), hashes)


def test_global_pin_conflict_warning_and_unverified_version_are_quiet(tmp_path: Path) -> None:
    hashes = _source(tmp_path, {"pin_to_pin": "warning"})
    assert not warning_core_erc_check_candidates(tmp_path, _config(), hashes)
    hashes = _source(tmp_path, {"pin_to_pin": "ignore"})
    assert not ignored_core_erc_check_candidates(tmp_path, _config(version="10.0.6"), hashes)


@pytest.mark.parametrize("version", ["10.0.0", "10.0.5"])
def test_ignored_connected_no_connect_pin_is_reviewed(tmp_path: Path, version: str) -> None:
    hashes = _source(tmp_path, {"no_connect_connected": "ignore"})
    (candidate,) = ignored_core_erc_check_candidates(tmp_path, _config(version=version), hashes)
    assert candidate.evidence["check_id"] == ("no_connect_connected",)
    assert candidate.evidence["source_sha256"] == (hashes[PROJECT],)


def test_default_warning_for_connected_no_connect_pin_is_quiet(tmp_path: Path) -> None:
    hashes = _source(tmp_path, {"no_connect_connected": "warning"})
    assert not warning_core_erc_check_candidates(tmp_path, _config(), hashes)
    assert not ignored_core_erc_check_candidates(tmp_path, _config(), hashes)


@pytest.mark.parametrize("version", ["10.0.0", "10.0.5"])
def test_ignored_wire_endpoint_is_reviewed(tmp_path: Path, version: str) -> None:
    hashes = _source(tmp_path, {"unconnected_wire_endpoint": "ignore"})
    (candidate,) = ignored_core_erc_check_candidates(tmp_path, _config(version=version), hashes)
    assert candidate.evidence["check_id"] == ("unconnected_wire_endpoint",)
    assert candidate.evidence["source_sha256"] == (hashes[PROJECT],)


def test_wire_endpoint_default_warning_is_quiet(tmp_path: Path) -> None:
    hashes = _source(tmp_path, {"unconnected_wire_endpoint": "warning"})
    assert not warning_core_erc_check_candidates(tmp_path, _config(), hashes)
    assert not ignored_core_erc_check_candidates(tmp_path, _config(), hashes)


@pytest.mark.parametrize("version", ["10.0.0", "10.0.5"])
def test_ignored_dangling_label_is_reviewed(tmp_path: Path, version: str) -> None:
    hashes = _source(tmp_path, {"label_dangling": "ignore"})
    (candidate,) = ignored_core_erc_check_candidates(tmp_path, _config(version=version), hashes)
    assert candidate.evidence["check_id"] == ("label_dangling",)
    assert candidate.evidence["source_sha256"] == (hashes[PROJECT],)


def test_dangling_label_error_is_quiet(tmp_path: Path) -> None:
    hashes = _source(tmp_path, {"label_dangling": "error"})
    assert not ignored_core_erc_check_candidates(tmp_path, _config(), hashes)
    assert not warning_core_erc_check_candidates(tmp_path, _config(), hashes)


@pytest.mark.parametrize("version", ["10.0.0", "10.0.5"])
def test_ignored_dangling_no_connect_marker_is_reviewed(tmp_path: Path, version: str) -> None:
    hashes = _source(tmp_path, {"no_connect_dangling": "ignore"})
    (candidate,) = ignored_core_erc_check_candidates(tmp_path, _config(version=version), hashes)
    assert candidate.evidence["check_id"] == ("no_connect_dangling",)
    assert candidate.evidence["source_sha256"] == (hashes[PROJECT],)


def test_dangling_no_connect_marker_warning_is_quiet(tmp_path: Path) -> None:
    hashes = _source(tmp_path, {"no_connect_dangling": "warning"})
    assert not ignored_core_erc_check_candidates(tmp_path, _config(), hashes)
    assert not warning_core_erc_check_candidates(tmp_path, _config(), hashes)


@pytest.mark.parametrize("version", ["10.0.0", "10.0.5"])
def test_dangling_label_warning_downgrade_is_reviewed(tmp_path: Path, version: str) -> None:
    hashes = _source(tmp_path, {"label_dangling": "warning"})
    (candidate,) = warning_core_erc_check_candidates(tmp_path, _config(version=version), hashes)
    assert candidate.evidence["check_id"] == ("label_dangling",)
    assert candidate.evidence["configured_severity"] == ("warning",)
    assert not ignored_core_erc_check_candidates(tmp_path, _config(version=version), hashes)


def test_dangling_label_warning_unverified_version_is_quiet(tmp_path: Path) -> None:
    hashes = _source(tmp_path, {"label_dangling": "warning"})
    assert not warning_core_erc_check_candidates(tmp_path, _config(version="10.0.6"), hashes)


@pytest.mark.parametrize("version", ["10.0.0", "10.0.5"])
def test_ignored_multiple_net_names_is_reviewed(tmp_path: Path, version: str) -> None:
    hashes = _source(tmp_path, {"multiple_net_names": "ignore"})
    (candidate,) = ignored_core_erc_check_candidates(tmp_path, _config(version=version), hashes)
    assert candidate.evidence["check_id"] == ("multiple_net_names",)
    assert candidate.evidence["source_sha256"] == (hashes[PROJECT],)


def test_multiple_net_names_default_warning_is_quiet(tmp_path: Path) -> None:
    hashes = _source(tmp_path, {"multiple_net_names": "warning"})
    assert not ignored_core_erc_check_candidates(tmp_path, _config(), hashes)
    assert not warning_core_erc_check_candidates(tmp_path, _config(), hashes)


@pytest.mark.parametrize("severity", ["ignore", "warning"])
@pytest.mark.parametrize("version", ["10.0.0", "10.0.5"])
def test_wire_dangling_severity_changes_are_reviewed(
    tmp_path: Path, severity: str, version: str
) -> None:
    hashes = _source(tmp_path, {"wire_dangling": severity})
    check = (
        ignored_core_erc_check_candidates
        if severity == "ignore"
        else warning_core_erc_check_candidates
    )
    (candidate,) = check(tmp_path, _config(version=version), hashes)
    assert candidate.evidence["check_id"] == ("wire_dangling",)
    assert candidate.evidence["configured_severity"] == (severity,)
    assert candidate.evidence["source_sha256"] == (hashes[PROJECT],)


def test_wire_dangling_default_error_is_quiet(tmp_path: Path) -> None:
    hashes = _source(tmp_path, {"wire_dangling": "error"})
    assert not ignored_core_erc_check_candidates(tmp_path, _config(), hashes)
    assert not warning_core_erc_check_candidates(tmp_path, _config(), hashes)


@pytest.mark.parametrize("severity", ["ignore", "warning"])
@pytest.mark.parametrize("version", ["10.0.0", "10.0.5"])
def test_unresolved_variable_severity_changes_are_reviewed(
    tmp_path: Path, severity: str, version: str
) -> None:
    hashes = _source(tmp_path, {"unresolved_variable": severity})
    check = (
        ignored_core_erc_check_candidates
        if severity == "ignore"
        else warning_core_erc_check_candidates
    )
    (candidate,) = check(tmp_path, _config(version=version), hashes)
    assert candidate.evidence["check_id"] == ("unresolved_variable",)
    assert candidate.evidence["configured_severity"] == (severity,)
    assert candidate.evidence["source_sha256"] == (hashes[PROJECT],)


def test_unresolved_variable_default_error_is_quiet(tmp_path: Path) -> None:
    hashes = _source(tmp_path, {"unresolved_variable": "error"})
    assert not ignored_core_erc_check_candidates(tmp_path, _config(), hashes)
    assert not warning_core_erc_check_candidates(tmp_path, _config(), hashes)


@pytest.mark.parametrize("severity", ["ignore", "warning"])
@pytest.mark.parametrize("version", ["10.0.0", "10.0.5"])
def test_hierarchical_label_severity_changes_are_reviewed(
    tmp_path: Path, severity: str, version: str
) -> None:
    hashes = _source(tmp_path, {"hier_label_mismatch": severity})
    check = (
        ignored_core_erc_check_candidates
        if severity == "ignore"
        else warning_core_erc_check_candidates
    )
    (candidate,) = check(tmp_path, _config(version=version), hashes)
    assert candidate.evidence["check_id"] == ("hier_label_mismatch",)
    assert candidate.evidence["configured_severity"] == (severity,)
    assert candidate.evidence["source_sha256"] == (hashes[PROJECT],)


def test_hierarchical_label_default_error_is_quiet(tmp_path: Path) -> None:
    hashes = _source(tmp_path, {"hier_label_mismatch": "error"})
    assert not ignored_core_erc_check_candidates(tmp_path, _config(), hashes)
    assert not warning_core_erc_check_candidates(tmp_path, _config(), hashes)


@pytest.mark.parametrize("version", ["10.0.0", "10.0.5"])
def test_ignored_ground_pin_warning_is_reviewed(tmp_path: Path, version: str) -> None:
    hashes = _source(tmp_path, {"ground_pin_not_ground": "ignore"})
    (candidate,) = ignored_core_erc_check_candidates(tmp_path, _config(version=version), hashes)
    assert candidate.evidence["check_id"] == ("ground_pin_not_ground",)
    assert candidate.evidence["source_sha256"] == (hashes[PROJECT],)


def test_ground_pin_default_warning_is_quiet(tmp_path: Path) -> None:
    hashes = _source(tmp_path, {"ground_pin_not_ground": "warning"})
    assert not ignored_core_erc_check_candidates(tmp_path, _config(), hashes)
    assert not warning_core_erc_check_candidates(tmp_path, _config(), hashes)


@pytest.mark.parametrize("version", ["10.0.0", "10.0.5"])
def test_ignored_bus_member_warning_is_reviewed(tmp_path: Path, version: str) -> None:
    hashes = _source(tmp_path, {"net_not_bus_member": "ignore"})
    (candidate,) = ignored_core_erc_check_candidates(tmp_path, _config(version=version), hashes)
    assert candidate.evidence["check_id"] == ("net_not_bus_member",)
    assert candidate.evidence["source_sha256"] == (hashes[PROJECT],)


def test_bus_member_default_warning_is_quiet(tmp_path: Path) -> None:
    hashes = _source(tmp_path, {"net_not_bus_member": "warning"})
    assert not ignored_core_erc_check_candidates(tmp_path, _config(), hashes)
    assert not warning_core_erc_check_candidates(tmp_path, _config(), hashes)


@pytest.mark.parametrize("severity", ["ignore", "warning"])
@pytest.mark.parametrize("version", ["10.0.0", "10.0.5"])
def test_bus_to_net_severity_changes_are_reviewed(
    tmp_path: Path, severity: str, version: str
) -> None:
    hashes = _source(tmp_path, {"bus_to_net_conflict": severity})
    check = (
        ignored_core_erc_check_candidates
        if severity == "ignore"
        else warning_core_erc_check_candidates
    )
    (candidate,) = check(tmp_path, _config(version=version), hashes)
    assert candidate.evidence["check_id"] == ("bus_to_net_conflict",)
    assert candidate.evidence["configured_severity"] == (severity,)
    assert candidate.evidence["source_sha256"] == (hashes[PROJECT],)


def test_bus_to_net_default_error_is_quiet(tmp_path: Path) -> None:
    hashes = _source(tmp_path, {"bus_to_net_conflict": "error"})
    assert not ignored_core_erc_check_candidates(tmp_path, _config(), hashes)
    assert not warning_core_erc_check_candidates(tmp_path, _config(), hashes)
