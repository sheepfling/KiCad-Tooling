"""Focused source-bound coverage for numbered connector return labels."""

from __future__ import annotations

import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from kicad_tooling import ci_hosted_connector_return_context as connector_return_context
from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.models import CommandEvidence, DesignLintPolicy, NetlistContract
from tests.design_lint_fixtures.connector_return_cases import (
    pwm_return_case_contracts,
    ret_return_label_case_contracts,
)
from tests.native_fixture_support import assert_native_fixture_mounts
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.return_path_lint]

_PWM_CASES = tuple(pwm_return_case_contracts())
_RET_CASES = tuple(
    case for case in ret_return_label_case_contracts() if case not in {"vmot-rail", "vminus-rail"}
)


@pytest.mark.parametrize("lane_name", ("pwm", "ret"))
def test_focused_return_lanes_export_only_their_synthetic_cases(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, lane_name: str
) -> None:
    from kicad_tooling.ci_hosted_connector_return_lane import (
        numbered_pwm_return_fixture_lane,
        ret_return_label_fixture_lane,
    )

    root = tmp_path.resolve()
    image = PINNED_NATIVE_KICAD_IMAGES["10.0.0"]
    config = SimpleNamespace(image=image, kicad_version="10.0.0")
    if lane_name == "pwm":
        lane = numbered_pwm_return_fixture_lane
        observed = pwm_return_case_contracts()
        cases = _PWM_CASES
    else:
        lane = ret_return_label_fixture_lane
        observed = ret_return_label_case_contracts()
        cases = _RET_CASES

    def fake_run_command(root: Path, argv: tuple[str, ...], timeout: int) -> CommandEvidence:
        assert root == tmp_path.resolve()
        assert timeout == 600
        assert "--network" in argv
        assert argv[argv.index("--network") + 1] == "none"
        assert "--read-only" in argv
        assert argv[argv.index("--entrypoint") + 1] == "/bin/sh"
        assert image in argv

        mounts = tuple(argv[index + 1] for index, item in enumerate(argv[:-1]) if item == "-v")
        assert len(mounts) == 2
        source_mount = next(item for item in mounts if item.endswith(":/fixtures:ro"))
        output_mount = next(item for item in mounts if item.endswith(":/output:rw"))
        source_directory = Path(source_mount.removesuffix(":/fixtures:ro"))
        output_directory = Path(output_mount.removesuffix(":/output:rw"))
        assert {item.name for item in source_directory.iterdir()} == {
            f"{case}.kicad_sch" for case in cases
        }
        for case in cases:
            for run in ("first", "repeat"):
                (output_directory / f"{case}.{run}.netlist.xml").write_text(
                    f"synthetic {case} netlist {run}\n", encoding="utf-8"
                )
        return CommandEvidence(
            argv=argv,
            started_utc="2026-10-12T00:00:00+00:00",
            returncode=0,
            stdout="kicad_version=10.0.0\n",
        )

    def fake_read_netlist(path: Path) -> NetlistContract:
        case = path.name.split(".", 1)[0]
        return observed[case]

    monkeypatch.setattr(connector_return_context, "selected_config", lambda *_args: config)
    monkeypatch.setattr(connector_return_context, "run_command", fake_run_command)
    monkeypatch.setattr(connector_return_context, "read_netlist", fake_read_netlist)

    log = HostedLog(root, "numbered-pwm-return-unit")
    lane(root, project="synthetic", image=image, log=log)

    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    results = {
        item["stage"]: item
        for item in events
        if item.get("stage", "").startswith("connector-return-fixture/")
    }
    assert set(results) == {
        "connector-return-fixture/native-export",
        *(f"connector-return-fixture/{case}" for case in cases),
    }
    for case in cases:
        result = results[f"connector-return-fixture/{case}"]
        assert result["status"] == "PASS"
        assert result["repeatable"] == "true"
        assert result["normalized_netlist_sha256"] == result["repeat_normalized_netlist_sha256"]


@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="native connector fixtures run in the digest-pinned package acceptance lane",
)
@pytest.mark.parametrize(
    ("project", "version"),
    (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5")),
)
def test_native_numbered_pwm_return_fault_and_control_are_focused_and_repeatable(
    tmp_path: Path, project: str, version: str
) -> None:
    from kicad_tooling.ci_hosted_connector_return_lane import numbered_pwm_return_fixture_lane

    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path,
        DesignLintPolicy(),
        project_id=project,
        kicad_version=version,
        image=image,
    )
    config = selected_config(root, project)
    assert config.kicad_version == version
    assert config.image == image

    log = HostedLog(root, f"native-numbered-pwm-return-{project}")
    numbered_pwm_return_fixture_lane(root, project=project, image=config.image, log=log)

    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    results = {
        item["stage"]: item
        for item in events
        if item.get("stage", "").startswith("connector-return-fixture/")
    }
    assert set(results) == {
        "connector-return-fixture/native-export",
        *(f"connector-return-fixture/{case}" for case in _PWM_CASES),
    }
    native_export = results["connector-return-fixture/native-export"]
    assert native_export["status"] == "PASS"
    assert native_export["kicad_version"] == version
    assert (
        tuple(
            source_hash.split(":", 1)[0]
            for source_hash in native_export["source_hashes"].split(",")
        )
        == _PWM_CASES
    )
    assert_native_fixture_mounts(root, native_export["command_receipt"])

    fault = results["connector-return-fixture/four-db9-pwm-fault"]
    assert fault["status"] == "PASS"
    assert fault["lint_status"] == "REVIEW"
    assert set(fault["findings"].split(",")) == {
        "connector.repeated_pin_function",
        "net.numbered_returns",
    }
    assert fault["kicad_version"] == version
    assert fault["repeatable"] == "true"
    assert fault["normalized_netlist_sha256"] == fault["repeat_normalized_netlist_sha256"]

    control = results["connector-return-fixture/four-db9-pwm-control"]
    assert control["status"] == "PASS"
    assert control["lint_status"] == "PASS"
    assert control["findings"] == "none"
    assert control["kicad_version"] == version
    assert control["repeatable"] == "true"
    assert control["normalized_netlist_sha256"] == control["repeat_normalized_netlist_sha256"]


@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="native connector fixtures run in the digest-pinned package acceptance lane",
)
@pytest.mark.parametrize(
    ("project", "version"),
    (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5")),
)
def test_native_ret_return_label_fault_and_control_are_focused_and_repeatable(
    tmp_path: Path, project: str, version: str
) -> None:
    from kicad_tooling.ci_hosted_connector_return_lane import ret_return_label_fixture_lane

    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path,
        DesignLintPolicy(),
        project_id=project,
        kicad_version=version,
        image=image,
    )
    config = selected_config(root, project)
    assert config.kicad_version == version
    assert config.image == image

    log = HostedLog(root, f"native-ret-return-labels-{project}")
    ret_return_label_fixture_lane(root, project=project, image=config.image, log=log)

    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    results = {
        item["stage"]: item
        for item in events
        if item.get("stage", "").startswith("connector-return-fixture/")
    }
    assert set(results) == {
        "connector-return-fixture/native-export",
        *(f"connector-return-fixture/{case}" for case in _RET_CASES),
    }
    native_export = results["connector-return-fixture/native-export"]
    assert native_export["status"] == "PASS"
    assert native_export["kicad_version"] == version
    assert (
        tuple(
            source_hash.split(":", 1)[0]
            for source_hash in native_export["source_hashes"].split(",")
        )
        == _RET_CASES
    )
    assert_native_fixture_mounts(root, native_export["command_receipt"])

    compact_fault = results["connector-return-fixture/cpu-numbered-fault"]
    compact_control = results["connector-return-fixture/cpu-numbered-control"]
    assert compact_fault["status"] == "PASS"
    assert compact_fault["lint_status"] == "REVIEW"
    assert "net.numbered_returns" in compact_fault["findings"].split(",")
    assert compact_control["status"] == "PASS"
    assert compact_control["lint_status"] == "PASS"
    assert compact_control["findings"] == "none"

    numbered = results["connector-return-fixture/ret-numbered-fault"]
    assert numbered["status"] == "PASS"
    assert numbered["lint_status"] == "REVIEW"
    assert "net.numbered_returns" in numbered["findings"].split(",")
    assert "net.return_labels_without_pin_roles" not in numbered["findings"].split(",")
    unindexed = results["connector-return-fixture/ret-unindexed-fault"]
    assert unindexed["status"] == "PASS"
    assert unindexed["lint_status"] == "REVIEW"
    assert "net.return_labels_without_pin_roles" in unindexed["findings"].split(",")
    assert "net.numbered_returns" not in unindexed["findings"].split(",")
    avss_dvss = results["connector-return-fixture/avss-dvss-fault"]
    assert avss_dvss["status"] == "PASS"
    assert avss_dvss["lint_status"] == "REVIEW"
    assert "net.return_labels_without_pin_roles" in avss_dvss["findings"].split(",")
    assert "net.numbered_returns" not in avss_dvss["findings"].split(",")
    avss_dvss_control = results["connector-return-fixture/avss-dvss-control"]
    assert avss_dvss_control["status"] == "PASS"
    assert not {
        "net.numbered_returns",
        "net.return_labels_without_pin_roles",
    } & set(avss_dvss_control["findings"].split(","))
    control = results["connector-return-fixture/ret-control"]
    vss_control = results["connector-return-fixture/vss-control"]
    assert control["status"] == "PASS"
    assert not {
        "net.numbered_returns",
        "net.return_labels_without_pin_roles",
    } & set(control["findings"].split(","))
    assert vss_control["status"] == "PASS"
    assert vss_control["lint_status"] == "PASS"
    assert vss_control["findings"] == "none"
    for result in (
        compact_fault,
        compact_control,
        numbered,
        unindexed,
        avss_dvss,
        avss_dvss_control,
        control,
        vss_control,
    ):
        assert result["kicad_version"] == version
        assert result["repeatable"] == "true"
        assert result["normalized_netlist_sha256"] == result["repeat_normalized_netlist_sha256"]
