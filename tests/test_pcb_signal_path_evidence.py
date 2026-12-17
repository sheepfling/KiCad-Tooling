"""Source-binding tests for synthetic mapped PCB signal-path coverage."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path

import pytest

from kicad_tooling.hwrepo import pcb_drc_source_evidence as drc_evidence
from kicad_tooling.hwrepo import pcb_drc_source_scan
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import (
    CheckEvidence,
    CommandEvidence,
    PcbConnectivitySnapshot,
    PcbSignalPathRuleCoverageReport,
    ProjectConfig,
    ProjectKind,
    ValidationSummary,
)
from kicad_tooling.hwrepo.pcb_drc_source_scan import scan_source_bound_signal_path_map
from kicad_tooling.hwrepo.pcb_geometry_receipts import write_pcb_geometry_snapshot
from tests.design_lint_fixtures.pcb_signal_path import (
    path_map,
    source_netlist,
)
from tests.design_lint_fixtures.pcb_signal_path_source import (
    SourceBoundFixture,
    source_bound_fixture,
)


@pytest.mark.parametrize(
    "failure",
    ["project", "kind", "version", "image", "source_scope", "source_unchanged", "missing"],
)
def test_drc_evidence_rejects_unbound_native_summary(tmp_path: Path, failure: str) -> None:
    config, source_hashes, native, *_ = source_bound_fixture(tmp_path)
    summary_path = native / "summary.json"
    summary = read_model(summary_path, ValidationSummary)
    checks = dict(summary.checks)
    if failure == "project":
        summary = summary.model_copy(update={"project_id": "other-project"})
    elif failure == "kind":
        summary = summary.model_copy(update={"project_kind": ProjectKind.SCHEMATIC})
    elif failure in {"version", "image"}:
        field = "observed_version" if failure == "version" else "image"
        checks["toolchain"] = checks["toolchain"].model_copy(update={field: "different"})
    elif failure == "missing":
        del checks["source_unchanged"]
    else:
        checks[failure] = checks[failure].model_copy(update={"source_hashes": {}})
    write_model(summary_path, summary.model_copy(update={"checks": checks}))

    with pytest.raises(ValueError, match="Native (summary|source_)"):
        drc_evidence.source_bound_drc_evidence(tmp_path, config, source_hashes, native)


def test_failed_native_drc_can_still_supply_bound_evidence(tmp_path: Path) -> None:
    config, source_hashes, native, *_ = source_bound_fixture(tmp_path)
    summary_path = native / "summary.json"
    summary = read_model(summary_path, ValidationSummary)
    command_path = native / "drc.command.json"
    command = read_model(command_path, CommandEvidence).model_copy(update={"returncode": 5})
    write_model(command_path, command)
    report_path = native / "drc.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report["unconnected_items"] = [{"type": "unconnected_items", "severity": "error"}]
    report_path.write_text(json.dumps(report), encoding="utf-8")
    checks = dict(summary.checks)
    checks["drc"] = CheckEvidence(status="FAIL", returncode=5, findings=1)
    summary = summary.model_copy(
        update={
            "status": "FAIL",
            "checks": checks,
            "artifacts_sha256": {
                **summary.artifacts_sha256,
                "drc.command.json": digest(command_path),
                "drc.json": digest(report_path),
            },
        }
    )
    write_model(summary_path, summary)

    evidence = drc_evidence.source_bound_drc_evidence(tmp_path, config, source_hashes, native)
    assert evidence.native_drc_sha256 == summary.artifacts_sha256["drc.json"]


@pytest.mark.parametrize("name", ["summary.json", "drc.json", "drc.command.json"])
@pytest.mark.parametrize("remove", [False, True])
def test_drc_evidence_rechecks_receipts_after_evaluation(
    tmp_path: Path, name: str, remove: bool
) -> None:
    config, source_hashes, native, *_ = source_bound_fixture(tmp_path)
    evidence = drc_evidence.source_bound_drc_evidence(tmp_path, config, source_hashes, native)
    target = native / name
    if remove:
        target.unlink()
    else:
        target.write_bytes(target.read_bytes() + b" ")
    with pytest.raises(ValueError, match="changed while checking DRC"):
        drc_evidence.verify_source_bound_drc_unchanged(tmp_path, config, source_hashes, evidence)


@pytest.mark.parametrize("name", ["summary.json", "drc.json", "drc.command.json"])
def test_drc_evidence_rejects_receipt_changed_during_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    config, source_hashes, native, *_ = source_bound_fixture(tmp_path)
    target = native / name
    original_read = drc_evidence.read_regular_bytes

    def changing_read(path: Path):
        contents, state = original_read(path)
        if path == target:
            return contents + b" ", state
        return contents, state

    monkeypatch.setattr(drc_evidence, "read_regular_bytes", changing_read)
    with pytest.raises(ValueError, match="changed while checking DRC"):
        drc_evidence.source_bound_drc_evidence(tmp_path, config, source_hashes, native)


def scan_fixture(
    root: Path,
    *,
    fixture: SourceBoundFixture | None = None,
    snapshot: PcbConnectivitySnapshot | None = None,
    snapshot_hash: str | None = None,
) -> PcbSignalPathRuleCoverageReport:
    (
        config,
        source_hashes,
        native,
        default_snapshot,
        snapshot_path,
        default_snapshot_hash,
        pcb_command,
        pcb_command_path,
        pcb_command_hash,
    ) = source_bound_fixture(root) if fixture is None else fixture
    chosen_snapshot = snapshot or default_snapshot
    if snapshot is not None:
        write_pcb_geometry_snapshot(snapshot_path, snapshot)
    return scan_source_bound_signal_path_map(
        root,
        config,
        path_map(),
        source_netlist(),
        source_hashes,
        native,
        chosen_snapshot,
        snapshot_path,
        snapshot_hash or (digest(snapshot_path) if snapshot is not None else default_snapshot_hash),
        pcb_command,
        pcb_command_path,
        pcb_command_hash,
        "review",
    )


def test_source_bound_signal_path_report_binds_native_inputs(tmp_path: Path) -> None:
    report = scan_fixture(tmp_path)

    assert report.status == "INCOMPLETE"
    clock = next(entry for entry in report.entries if entry.id == "clock")
    assert clock.constraints[0].status == "UNSUPPORTED"
    assert report.mode == "review"
    assert report.board_sha256 is not None
    assert report.native_drc_sha256 is not None
    assert report.pcb_snapshot_sha256 is not None
    assert report.pcb_command_sha256 is not None
    assert [entry.id for entry in report.entries] == ["clock", "data", "serial-bundle"]


def test_source_bound_signal_path_report_keeps_disconnected_copper_incomplete(
    tmp_path: Path,
) -> None:
    fixture = source_bound_fixture(tmp_path)
    snapshot = fixture[3]
    pads = tuple(
        pad.model_copy(update={"connected_pads": (pad.pad,)})
        if pad.pad in {"J1.1", "U1.1"}
        else pad
        for pad in snapshot.pads
    )
    disconnected = snapshot.model_copy(update={"pads": pads})
    report = scan_fixture(tmp_path, fixture=fixture, snapshot=disconnected)

    clock = next(entry for entry in report.entries if entry.id == "clock")
    assert report.status == "INCOMPLETE"
    assert clock.status == "INCOMPLETE"
    assert "same native copper component" in " ".join(clock.issues)


def test_source_bound_signal_path_report_rejects_stale_snapshot_digest(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="snapshot differs"):
        scan_fixture(tmp_path, snapshot_hash="e" * 64)


@pytest.mark.parametrize("record", ["snapshot", "command"])
def test_signal_path_rejects_typed_record_not_matching_retained_receipt(
    tmp_path: Path, record: str
) -> None:
    (
        config,
        source_hashes,
        native,
        snapshot,
        snapshot_path,
        snapshot_hash,
        command,
        command_path,
        command_hash,
    ) = source_bound_fixture(tmp_path)
    if record == "snapshot":
        snapshot = snapshot.model_copy(update={"zones_refilled": False})
    else:
        command = command.model_copy(update={"started_utc": "different"})
    with pytest.raises(ValueError, match=f"{record} differs"):
        scan_source_bound_signal_path_map(
            tmp_path,
            config,
            path_map(),
            source_netlist(),
            source_hashes,
            native,
            snapshot,
            snapshot_path,
            snapshot_hash,
            command,
            command_path,
            command_hash,
            "review",
        )


@pytest.mark.parametrize("name", ["pcb-connectivity.json", "pcb.command.json"])
def test_signal_path_rechecks_geometry_receipts_after_evaluation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    fixture = source_bound_fixture(tmp_path)
    original = pcb_drc_source_scan.verify_source_bound_drc_unchanged

    def mutate_after_evaluation(
        root: Path,
        config: ProjectConfig,
        source_hashes: Mapping[str, str],
        evidence: drc_evidence.BoundDrcEvidence,
    ) -> None:
        original(root, config, source_hashes, evidence)
        target = fixture[2] / name
        target.write_bytes(target.read_bytes() + b" ")

    monkeypatch.setattr(
        pcb_drc_source_scan, "verify_source_bound_drc_unchanged", mutate_after_evaluation
    )
    with pytest.raises(ValueError, match="differs from source-bound evidence"):
        scan_fixture(tmp_path, fixture=fixture)


def test_drc_rules_must_parse_the_bound_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config, source_hashes, native, *_ = source_bound_fixture(tmp_path)
    original_read = drc_evidence.read_regular_bytes

    def changed_rules(path: Path):
        contents, state = original_read(path)
        return (contents + b" " if path.suffix == ".kicad_dru" else contents), state

    monkeypatch.setattr(drc_evidence, "read_regular_bytes", changed_rules)
    with pytest.raises(ValueError, match="rules changed while checking DRC"):
        drc_evidence.source_bound_drc_evidence(tmp_path, config, source_hashes, native)


@pytest.mark.parametrize("flag", ("--schematic-parity", "--refill-zones"))
def test_native_drc_requires_project_check_flags(tmp_path: Path, flag: str) -> None:
    config, source_hashes, native, *_ = source_bound_fixture(tmp_path)
    command_path = native / "drc.command.json"
    command = read_model(command_path, CommandEvidence)
    write_model(
        command_path,
        command.model_copy(update={"argv": tuple(arg for arg in command.argv if arg != flag)}),
    )
    summary_path = native / "summary.json"
    summary = read_model(summary_path, ValidationSummary)
    write_model(
        summary_path,
        summary.model_copy(
            update={
                "artifacts_sha256": {
                    **summary.artifacts_sha256,
                    "drc.command.json": digest(command_path),
                }
            }
        ),
    )
    with pytest.raises(ValueError, match="required (schematic parity|zone refill)"):
        drc_evidence.source_bound_drc_evidence(tmp_path, config, source_hashes, native)


@pytest.mark.parametrize(
    ("field", "value", "message"),
    (
        ("$schema", "https://example.invalid/drc.json", "unexpected schema"),
        ("included_severities", ["error", "warning"], "required severities"),
    ),
)
def test_native_drc_requires_complete_report_scope(
    tmp_path: Path, field: str, value: object, message: str
) -> None:
    config, source_hashes, native, *_ = source_bound_fixture(tmp_path)
    report_path = native / "drc.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report[field] = value
    report_path.write_text(json.dumps(report), encoding="utf-8")
    summary_path = native / "summary.json"
    summary = read_model(summary_path, ValidationSummary)
    write_model(
        summary_path,
        summary.model_copy(
            update={
                "artifacts_sha256": {**summary.artifacts_sha256, "drc.json": digest(report_path)}
            }
        ),
    )
    with pytest.raises(ValueError, match=message):
        drc_evidence.source_bound_drc_evidence(tmp_path, config, source_hashes, native)


@pytest.mark.parametrize(
    ("category", "value", "message"),
    (
        ("violations", None, "violations inventory"),
        ("unconnected_items", {}, "unconnected_items inventory"),
        ("schematic_parity", None, "schematic_parity inventory"),
        ("ignored_checks", [{"key": ""}], "malformed or duplicate"),
        ("ignored_checks", [{"key": "clearance"}, {"key": "clearance"}], "malformed or duplicate"),
    ),
)
def test_native_drc_rejects_incomplete_or_ambiguous_inventories(
    tmp_path: Path, category: str, value: object, message: str
) -> None:
    config, source_hashes, native, *_ = source_bound_fixture(tmp_path)
    report_path = native / "drc.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report[category] = value
    report_path.write_text(json.dumps(report), encoding="utf-8")
    summary_path = native / "summary.json"
    summary = read_model(summary_path, ValidationSummary)
    write_model(
        summary_path,
        summary.model_copy(
            update={
                "artifacts_sha256": {**summary.artifacts_sha256, "drc.json": digest(report_path)}
            }
        ),
    )
    with pytest.raises(ValueError, match=message):
        drc_evidence.source_bound_drc_evidence(tmp_path, config, source_hashes, native)
