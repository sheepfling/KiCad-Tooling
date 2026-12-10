"""Shared project configuration capture preserves exact source identities."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.project_configuration_identity_models import (
    ProjectConfigurationIdentity,
)
from kicad_tooling.hwrepo.project_configuration_sources import (
    capture_project_configuration_by_id,
    capture_project_configuration_by_manifest,
    capture_project_configuration_selection,
)
from kicad_tooling.hwrepo.project_models import ProjectManifest, ProjectTestContract
from tests.synthetic_design_lint_project import synthetic_design_lint_project

pytestmark = pytest.mark.evidence_lint


def test_project_id_and_manifest_capture_share_the_same_source_bound_config(
    tmp_path: Path,
) -> None:
    root, _ = synthetic_design_lint_project(tmp_path, DesignLintPolicy())

    by_id = capture_project_configuration_by_id(root, "controller")
    by_manifest = capture_project_configuration_by_manifest(
        root,
        "projects/controller/project.json",
    )

    assert by_id.config == by_manifest.config
    assert by_id.identity == by_manifest.identity
    assert by_id.identity.project_id == "controller"
    assert by_id.identity.toolchain_id == by_id.config.toolchain_id
    assert by_id.identity.project_manifest.path == by_id.entry.source.path
    assert by_id.identity.checks_contract.path == by_id.config_document.test_contract.source.path
    assert by_id.identity.toolchains_catalog.path == by_id.toolchains_catalog_source.path
    assert by_id.identity.source_hashes == by_id.source_hashes
    assert (
        ProjectConfigurationIdentity.model_validate_json(by_id.identity.model_dump_json())
        == by_id.identity
    )
    assert by_id.entry.source == by_manifest.entry.source
    assert (
        by_id.config_document.test_contract.source
        == by_manifest.config_document.test_contract.source
    )
    assert by_id.toolchains_catalog_source == by_manifest.toolchains_catalog_source
    assert by_id.source_hashes == {
        by_id.entry.source.path: by_id.entry.source.sha256,
        by_id.config_document.test_contract.source.path: by_id.config_document.test_contract.source.sha256,
        by_id.toolchains_catalog_source.path: by_id.toolchains_catalog_source.sha256,
    }


@pytest.mark.parametrize(
    "identity_role",
    ("project_manifest", "checks_contract", "toolchains_catalog"),
)
def test_project_configuration_capture_rejects_changes_to_each_direct_source(
    tmp_path: Path,
    identity_role: str,
) -> None:
    root, _ = synthetic_design_lint_project(tmp_path, DesignLintPolicy())
    sources = capture_project_configuration_by_id(root, "controller")
    identity_source = getattr(sources.identity, identity_role)
    source_path = root / identity_source.path
    source_path.write_bytes(source_path.read_bytes() + b"\n")

    with pytest.raises(ValueError):
        sources.require_current(root)


def test_project_configuration_selection_shares_one_registry_and_catalog_capture(
    tmp_path: Path,
) -> None:
    root, _ = synthetic_design_lint_project(tmp_path, DesignLintPolicy())
    first = root / "projects" / "controller"
    second = root / "projects" / "actuator"
    (second / "kicad").mkdir(parents=True)
    (second / "tests").mkdir()
    for suffix in (".kicad_pro", ".kicad_sch", ".kicad_pcb"):
        (second / "kicad" / f"actuator{suffix}").write_text("synthetic source\n")
    manifest = read_model(first / "project.json", ProjectManifest)
    write_model(
        second / "project.json",
        manifest.model_copy(
            update={
                "id": "actuator",
                "project": "kicad/actuator.kicad_pro",
                "required_inputs": tuple(
                    f"kicad/actuator{suffix}"
                    for suffix in (".kicad_pro", ".kicad_sch", ".kicad_pcb")
                ),
            }
        ),
    )
    contract = read_model(first / "tests" / "contract.json", ProjectTestContract)
    write_model(second / "tests" / "contract.json", contract)

    selection = capture_project_configuration_selection(root, ("controller", "actuator"))

    assert selection.project_ids == ("controller", "actuator")
    assert selection.projects[0].registry is selection.registry
    assert selection.projects[1].registry is selection.registry
    assert selection.projects[0].toolchains_document is selection.toolchains_document
    assert selection.projects[1].toolchains_document is selection.toolchains_document
    assert selection.project("actuator") is selection.projects[1]
    selection.require_current(root)

    subset = selection.for_projects(("actuator",))
    assert subset.project_ids == ("actuator",)
    assert subset.registry is selection.registry
    assert subset.toolchains_document is selection.toolchains_document
    assert subset.projects[0] is selection.projects[1]
    subset.require_scope(("actuator",), label="Synthetic consumer")
    subset.require_contains_scope(("actuator",), label="Synthetic consumer")
    with pytest.raises(ValueError, match="does not contain project controller"):
        subset.for_projects(("controller",))
    with pytest.raises(ValueError, match="missing captured project configuration"):
        subset.require_contains_scope(("controller",), label="Synthetic consumer")

    controller_only = selection.for_projects(("controller",))
    extended = controller_only.capture_additional_projects(root, ("actuator",))
    captured_actuator = selection.project("actuator")
    extended_actuator = extended.project("actuator")
    assert captured_actuator is not None
    assert extended_actuator is not None
    assert extended.registry is controller_only.registry
    assert extended.toolchains_document is controller_only.toolchains_document
    assert extended.project("controller") is controller_only.project("controller")
    assert extended_actuator.identity == captured_actuator.identity
    extended.require_current(root)

    contract_path = second / "tests" / "contract.json"
    contract_path.write_text(contract_path.read_text() + "\n")
    with pytest.raises(ValueError, match="actuator.*source changed"):
        selection.require_current(root)
