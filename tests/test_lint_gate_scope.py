"""Tests for annotated lint tags that select explicit pytest modules."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from kicad_tooling.lint_gate_typecheck import typecheck_paths_for_rule
from scripts.lint_gate_scope import (
    configured_native_fixtures,
    main,
    parse_tag_message,
    read_message_scope,
    read_tag_scope,
    write_github_scope,
)

pytestmark = pytest.mark.architecture

_PROBE_FIXTURE = "KICAD_RUN_" + "NATIVE_PROBE_FIXTURES"
_OTHER_FIXTURE = "KICAD_RUN_" + "NATIVE_OTHER"
_RS485_FIXTURE = "KICAD_RUN_" + "NATIVE_RS485_DATA_LABEL_MISMATCH_FIXTURES"


def _git(repository: Path, *arguments: str) -> None:
    subprocess.run(("git", *arguments), cwd=repository, check=True, capture_output=True)


def _native_fixture_message(repository: Path) -> str:
    repository.mkdir(parents=True, exist_ok=True)
    (repository / "pyproject.toml").write_text(
        "[tool.pytest.ini_options]\n"
        'python_classes = ["Test*", "*Tests", "*Test"]\n'
        'python_functions = ["test_*"]\n',
        encoding="utf-8",
    )
    workflow = repository / ".github/workflows/tooling.yml"
    workflow.parent.mkdir(parents=True, exist_ok=True)
    workflow.write_text(f"{_PROBE_FIXTURE}: '1'\n", encoding="utf-8")
    test_module = repository / "tests/test_native_probe.py"
    test_module.parent.mkdir(parents=True, exist_ok=True)
    return (
        "Lint-Area: architecture\n"
        f"Native-Fixture: {_PROBE_FIXTURE}\n"
        "Test-Path: tests/test_native_probe.py\n"
    )


@pytest.mark.ci_lint
def test_explicit_test_paths_must_select_a_native_test_guarded_by_each_fixture(
    tmp_path: Path,
) -> None:
    repository = tmp_path / "repository"
    message = _native_fixture_message(repository)
    (repository / "tests/test_native_probe.py").write_text(
        "import pytest\n"
        "pytestmark = pytest.mark.architecture\n"
        "import os\n"
        "import pytest\n"
        "@pytest.mark.native_kicad\n"
        "@pytest.mark.skipif(\n"
        f"    os.environ.get('{_PROBE_FIXTURE}') != '1',\n"
        "    reason='requires the declared fixture lane',\n"
        ")\n"
        "def test_native_probe():\n"
        "    pass\n",
        encoding="utf-8",
    )

    scope = read_message_scope(message, repository)

    assert scope.native_fixtures == (_PROBE_FIXTURE,)
    assert scope.test_paths == ("tests/test_native_probe.py",)


@pytest.mark.ci_lint
@pytest.mark.parametrize(
    "source",
    (
        (
            "import os, pytest\n"
            f"pytestmark = [pytest.mark.native_kicad, pytest.mark.skipif("
            f"os.environ.get('{_PROBE_FIXTURE}') != '1')]\n"
            "def test_native_probe(): pass\n"
        ),
        (
            "import os, pytest\n"
            "@pytest.mark.native_kicad\n"
            f"@pytest.mark.skipif(os.environ.get('{_PROBE_FIXTURE}') != '1')\n"
            "class TestNativeProbe:\n"
            "    def test_export(self): pass\n"
        ),
        (
            "import os, pytest\n"
            "@pytest.mark.native_kicad\n"
            f"@pytest.mark.skipif(os.environ.get('{_PROBE_FIXTURE}') != '1')\n"
            "class NativeProbeTests:\n"
            "    def test_export(self): pass\n"
        ),
        (
            "import os, pytest\n"
            "@pytest.mark.native_kicad\n"
            f"@pytest.mark.skipif(os.environ.get('{_PROBE_FIXTURE}') != '1')\n"
            "class NativeProbeTest:\n"
            "    def test_export(self): pass\n"
        ),
    ),
)
def test_explicit_test_paths_accept_module_and_class_level_native_fixture_markers(
    tmp_path: Path, source: str
) -> None:
    repository = tmp_path / "repository"
    message = _native_fixture_message(repository)
    (repository / "tests/test_native_probe.py").write_text(
        "import pytest\npytestmark = pytest.mark.architecture\n" + source,
        encoding="utf-8",
    )

    scope = read_message_scope(message, repository)

    assert scope.native_fixtures == (_PROBE_FIXTURE,)


@pytest.mark.ci_lint
@pytest.mark.parametrize(
    "source",
    (
        (
            "import os, pytest\n"
            f"@pytest.mark.skipif(os.environ.get('{_PROBE_FIXTURE}') != '1')\n"
            "def test_native_probe(): pass\n"
        ),
        (
            "import os, pytest\n"
            "@pytest.mark.native_kicad\n"
            f"@pytest.mark.skipif(os.environ.get('{_OTHER_FIXTURE}') != '1')\n"
            "def test_native_probe(): pass\n"
        ),
        (
            "import os, pytest\n"
            "@pytest.mark.native_kicad\n"
            f"@pytest.mark.skipif(os.environ.get('{_PROBE_FIXTURE}') == '1')\n"
            "def test_native_probe(): pass\n"
        ),
        ("import pytest\n@pytest.mark.native_kicad\ndef test_native_probe(): pass\n"),
    ),
)
def test_explicit_test_paths_reject_missing_or_mismatched_native_fixture_guards(
    tmp_path: Path, source: str
) -> None:
    repository = tmp_path / "repository"
    message = _native_fixture_message(repository)
    (repository / "tests/test_native_probe.py").write_text(
        "import pytest\npytestmark = pytest.mark.architecture\n" + source,
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="no native_kicad test guarded"):
        read_message_scope(message, repository)


@pytest.mark.ci_lint
def test_annotated_area_tag_resolves_existing_test_paths_and_writes_action_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repository = tmp_path / "repository"
    workflow = repository / ".github/workflows/tooling.yml"
    workflow.parent.mkdir(parents=True)
    workflow.write_text("name: synthetic\n", encoding="utf-8")
    paths = ("tests/test_probe.py", "tests/nested/test_peer.py")
    for path in paths:
        target = repository / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            "import pytest\n"
            "pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]\n"
            "\ndef test_probe():\n    pass\n",
            encoding="utf-8",
        )
    _git(repository, "init", "-q")
    _git(repository, "config", "user.email", "lint-test@example.invalid")
    _git(repository, "config", "user.name", "Lint Test")
    _git(repository, "add", "--all")
    _git(repository, "commit", "-m", "Synthetic scoped test modules")
    _git(
        repository,
        "tag",
        "-a",
        "v0.9.0rc1",
        "-m",
        "Synthetic PCB lint gate",
        "-m",
        "Lint-Area: pcb_lint",
        "-m",
        f"Test-Path: {paths[0]}",
        "-m",
        f"Test-Path: {paths[1]}",
    )

    scope = read_tag_scope("v0.9.0rc1", repository)
    assert scope.test_paths == paths
    assert scope.pytest_markexpr == "design_lint and pcb_lint"

    output = tmp_path / "github-output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.delenv("GITHUB_ENV", raising=False)
    write_github_scope(scope)
    assert output.read_text(encoding="utf-8").splitlines() == [
        "markexpr=design_lint and pcb_lint",
        "pytestpaths=tests/test_probe.py,tests/nested/test_peer.py",
        f"typecheckpaths={','.join(scope.typecheck_paths)}",
    ]


def test_release_area_tag_uses_release_marker_without_design_lint() -> None:
    scope = parse_tag_message(
        "Fabrication output review gate\n\nLint-Area: release_lint\n",
        frozenset(),
    )

    assert scope.pytest_markexpr == "release_lint"


@pytest.mark.release_lint
def test_release_copper_arc_tag_selects_its_synthetic_and_native_tests() -> None:
    repository = Path(__file__).resolve().parents[1]
    paths = (
        "tests/test_release_fabrication_copper_arcs.py",
        "tests/test_release_fabrication_copper_arc_native.py",
        "tests/test_lint_gate_scope.py",
    )
    fixture = "KICAD_RUN_NATIVE_FABRICATION_COPPER_ARCS"
    message = "\n".join(
        (
            "Circular Gerber stroke review gate",
            "",
            "Lint-Area: release_lint",
            f"Native-Fixture: {fixture}",
            *(f"Test-Path: {path}" for path in paths),
        )
    )

    scope = parse_tag_message(message, configured_native_fixtures(repository))

    assert scope.pytest_markexpr == "release_lint"
    assert scope.native_fixtures == (fixture,)
    assert scope.test_paths == paths


@pytest.mark.release_lint
def test_release_rectangular_copper_tag_selects_bounded_native_coverage() -> None:
    repository = Path(__file__).resolve().parents[1]
    paths = (
        "tests/test_release_fabrication_copper_rectangular_pads.py",
        "tests/test_release_fabrication_copper_rotated_rectangles.py",
        "tests/test_release_fabrication_copper_rectangular_pad_native.py",
        "tests/test_release_fabrication_copper_review.py",
        "tests/test_release_fabrication_copper_regions.py",
        "tests/test_release_fabrication_copper_arcs.py",
        "tests/test_release_fabrication_copper_arc_native.py",
        "tests/test_release_fabrication_copper_determinism.py",
        "tests/test_release_models_architecture.py",
        "tests/test_fabrication_native_receipt_architecture.py",
        "tests/test_lint_gate_scope.py",
    )
    copper_fixture = "KICAD_RUN_NATIVE_FABRICATION_COPPER_REVIEW"
    arc_fixture = "KICAD_RUN_NATIVE_FABRICATION_COPPER_ARCS"
    message = "\n".join(
        (
            "Rectangular Gerber pad flash review gate",
            "",
            "Lint-Area: release_lint",
            f"Native-Fixture: {copper_fixture}",
            f"Native-Fixture: {arc_fixture}",
            *(f"Test-Path: {path}" for path in paths),
        )
    )

    scope = parse_tag_message(message, configured_native_fixtures(repository))

    assert scope.pytest_markexpr == "release_lint"
    assert scope.native_fixtures == (copper_fixture, arc_fixture)
    assert scope.test_paths == paths


@pytest.mark.release_lint
def test_release_obround_copper_tag_selects_bounded_native_coverage() -> None:
    repository = Path(__file__).resolve().parents[1]
    paths = (
        "tests/test_release_fabrication_copper_obround_pads.py",
        "tests/test_release_fabrication_copper_rotated_obrounds.py",
        "tests/test_release_fabrication_copper_obround_pad_native.py",
        "tests/test_release_fabrication_copper_rectangular_pads.py",
        "tests/test_release_fabrication_copper_rectangular_pad_native.py",
        "tests/test_release_fabrication_copper_review.py",
        "tests/test_release_fabrication_copper_native_review.py",
        "tests/test_release_fabrication_copper_regions.py",
        "tests/test_release_fabrication_copper_arcs.py",
        "tests/test_release_fabrication_copper_arc_native.py",
        "tests/test_release_models_architecture.py",
        "tests/test_fabrication_native_receipt_architecture.py",
        "tests/test_lint_gate_scope.py",
    )
    fixtures = (
        "KICAD_RUN_NATIVE_FABRICATION_COPPER_REVIEW",
        "KICAD_RUN_NATIVE_FABRICATION_COPPER_ARCS",
        "KICAD_RUN_NATIVE_FABRICATION_COPPER_OBROUND_PADS",
    )
    message = "\n".join(
        (
            "Obround Gerber pad flash review gate",
            "",
            "Lint-Area: release_lint",
            *(f"Native-Fixture: {fixture}" for fixture in fixtures),
            *(f"Test-Path: {path}" for path in paths),
        )
    )

    scope = parse_tag_message(message, configured_native_fixtures(repository))

    assert scope.pytest_markexpr == "release_lint"
    assert scope.native_fixtures == fixtures
    assert scope.test_paths == paths


@pytest.mark.release_lint
def test_release_roundrect_copper_tag_selects_bounded_native_coverage() -> None:
    repository = Path(__file__).resolve().parents[1]
    paths = (
        "tests/test_release_fabrication_copper_roundrect_pads.py",
        "tests/test_release_fabrication_copper_roundrect_pad_native.py",
        "tests/test_release_fabrication_copper_native_review.py",
        "tests/test_release_fabrication_copper_obround_pads.py",
        "tests/test_release_fabrication_copper_rotated_obrounds.py",
        "tests/test_release_fabrication_copper_obround_pad_native.py",
        "tests/test_release_fabrication_copper_rectangular_pads.py",
        "tests/test_release_fabrication_copper_rectangular_pad_native.py",
        "tests/test_release_fabrication_copper_review.py",
        "tests/test_release_fabrication_copper_determinism.py",
        "tests/test_release_fabrication_copper_regions.py",
        "tests/test_release_fabrication_copper_arcs.py",
        "tests/test_release_fabrication_copper_arc_native.py",
        "tests/test_release_models_architecture.py",
        "tests/test_fabrication_native_receipt_architecture.py",
        "tests/test_lint_gate_scope.py",
    )
    fixtures = (
        "KICAD_RUN_NATIVE_FABRICATION_COPPER_REVIEW",
        "KICAD_RUN_NATIVE_FABRICATION_COPPER_ARCS",
        "KICAD_RUN_NATIVE_FABRICATION_COPPER_OBROUND_PADS",
        "KICAD_RUN_NATIVE_FABRICATION_COPPER_ROUNDRECT_PADS",
    )
    message = "\n".join(
        (
            "Rounded-rectangle Gerber pad flash review gate",
            "",
            "Lint-Area: release_lint",
            *(f"Native-Fixture: {fixture}" for fixture in fixtures),
            *(f"Test-Path: {path}" for path in paths),
        )
    )

    scope = parse_tag_message(message, configured_native_fixtures(repository))

    assert scope.pytest_markexpr == "release_lint"
    assert scope.native_fixtures == fixtures
    assert scope.test_paths == paths


@pytest.mark.parametrize(
    "path",
    (
        "project/test_probe.py",
        "tests/helper.py",
        "tests/../tests/test_probe.py",
        "/tests/test_probe.py",
        "tests/test_probe.py,tests/test_peer.py",
        "tests/test_bad:name.py",
        "tests/test_bad\\name.py",
    ),
)
def test_lint_tag_rejects_invalid_test_module_paths(path: str) -> None:
    with pytest.raises(ValueError, match="beneath tests/"):
        parse_tag_message(f"Lint-Area: pcb_lint\nTest-Path: {path}\n", frozenset())


def test_lint_rule_tag_cannot_override_catalogued_test_selection() -> None:
    rule_id = "power.mapped_sequence_dependency_mismatch"
    with pytest.raises(ValueError, match="cannot narrow a Lint-Rule selection"):
        parse_tag_message(
            f"Lint-Rule: {rule_id}\nTest-Path: tests/test_probe.py\n",
            frozenset(),
            frozenset({rule_id}),
        )


def test_lint_tag_rejects_duplicate_test_module_paths() -> None:
    with pytest.raises(ValueError, match="paths must be unique"):
        parse_tag_message(
            "Lint-Area: pcb_lint\nTest-Path: tests/test_probe.py\nTest-Path: tests/test_probe.py\n",
            frozenset(),
        )


def test_prerelease_fabrication_native_lanes_are_enabled_only_by_tag_scope(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repository = Path(__file__).resolve().parents[1]
    workflow = (repository / ".github/workflows/tooling.yml").read_text(encoding="utf-8")
    scoped_step = workflow.split(
        "      - name: Check scoped lint gate and installed wheel against separate project\n",
        1,
    )[1].split("      - name: Keep stage logs", 1)[0]
    known_fixtures = configured_native_fixtures(repository)
    assert known_fixtures
    assert not any(fixture in scoped_step for fixture in known_fixtures)

    github_environment = tmp_path / "github-environment"
    monkeypatch.setenv("GITHUB_ENV", str(github_environment))
    default_scope = parse_tag_message(
        "Architecture gate\n\nLint-Area: architecture\n", known_fixtures
    )
    write_github_scope(default_scope)
    assert github_environment.read_text(encoding="utf-8") == ""

    selected_fixture = "KICAD_RUN_NATIVE_FABRICATION_COPPER_REVIEW"
    assert selected_fixture in known_fixtures
    native_scope = parse_tag_message(
        f"Copper review gate\n\nLint-Area: release_lint\nNative-Fixture: {selected_fixture}\n",
        known_fixtures,
    )
    write_github_scope(native_scope)
    assert github_environment.read_text(encoding="utf-8") == f"{selected_fixture}=1\n"


def test_annotated_area_tag_rejects_a_missing_test_module(tmp_path: Path) -> None:
    repository = tmp_path / "repository"
    workflow = repository / ".github/workflows/tooling.yml"
    workflow.parent.mkdir(parents=True)
    workflow.write_text("name: synthetic\n", encoding="utf-8")
    (repository / "tests").mkdir()
    _git(repository, "init", "-q")
    _git(repository, "config", "user.email", "lint-test@example.invalid")
    _git(repository, "config", "user.name", "Lint Test")
    _git(repository, "add", "--all")
    _git(repository, "commit", "-m", "Synthetic scoped test modules")
    _git(
        repository,
        "tag",
        "-a",
        "v0.9.0rc2",
        "-m",
        "Synthetic PCB lint gate",
        "-m",
        "Lint-Area: pcb_lint",
        "-m",
        "Test-Path: tests/test_missing.py",
    )
    with pytest.raises(ValueError, match="missing or outside tests"):
        read_tag_scope("v0.9.0rc2", repository)


@pytest.mark.ci_lint
def test_message_file_preflight_validates_rule_scope_without_writing_github_outputs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    message = tmp_path / "lint-tag-message.txt"
    message.write_text(
        f"Lint-Rule: bus.rs485_data_direction_label_mismatch\nNative-Fixture: {_RS485_FIXTURE}\n",
        encoding="utf-8",
    )
    github_output = tmp_path / "github-output"
    github_environment = tmp_path / "github-environment"
    monkeypatch.setenv("GITHUB_OUTPUT", str(github_output))
    monkeypatch.setenv("GITHUB_ENV", str(github_environment))

    assert main(["--message-file", str(message)]) == 0

    output_lines = capsys.readouterr().out.splitlines()
    assert output_lines == [
        'markexpr=design_lint and (design_lint_rule(rule_id="bus.rs485_data_direction_label_mismatch") or rule_gate_integrity)',
        f"typecheckpaths={','.join(typecheck_paths_for_rule('bus.rs485_data_direction_label_mismatch'))}",
        f"{_RS485_FIXTURE}=1",
    ]
    assert not github_output.exists()
    assert not github_environment.exists()


def test_message_file_preflight_rejects_missing_required_native_fixture(
    tmp_path: Path,
) -> None:
    message = tmp_path / "lint-tag-message.txt"
    message.write_text(
        "Lint-Rule: bus.rs485_data_direction_label_mismatch\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="requires Native-Fixture declarations"):
        main(["--message-file", str(message)])


@pytest.mark.design_lint
@pytest.mark.rule_gate_integrity
def test_rule_native_geometry_fixture_selects_catalogued_test_modules(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    repository = Path(__file__).resolve().parents[1]
    message = (
        "Lint-Rule: schematic.duplicate_datasheet_property_conflict\n"
        "Native-Fixture: KICAD_RUN_NATIVE_SCHEMATIC_GEOMETRY\n"
    )

    scope = read_message_scope(message, repository)

    assert scope.native_geometry_test_paths == (
        "tests/test_schematic_geometry_native_duplicate_value_property.py",
    )
    github_environment = tmp_path / "github-environment"
    monkeypatch.setenv("GITHUB_ENV", str(github_environment))
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    write_github_scope(scope)

    assert (
        "KICAD_NATIVE_SCHEMATIC_GEOMETRY_TEST_PATHS="
        "tests/test_schematic_geometry_native_duplicate_value_property.py\n"
    ) in github_environment.read_text(encoding="utf-8")
