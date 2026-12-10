"""Keep variant preparation source-current across the CLI and MCP routes."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from mcp import Client

import kicad_tooling.release as release_cli
from kicad_tooling.hwrepo import electrical_evidence, release_preparation, releasing
from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.project_models import ProjectRecord
from kicad_tooling.hwrepo.release import ReleaseRepositoryCapture
from kicad_tooling.hwrepo.release_operation_models import ReleasePreparationFailureReceipt
from kicad_tooling.hwrepo.release_report_models import ScopedReleasePortableReport
from tests.release_configuration_scope_support import build_variant_package


@pytest.mark.evidence_lint
def test_release_repository_capture_rechecks_product_supporting_files(
    tmp_path: Path,
) -> None:
    scenario = build_variant_package(tmp_path)
    capture = releasing.load_release_repository_capture(scenario.root, scenario.manifest)
    product_id = scenario.manifest.variants[0].product
    supporting = capture.repository.product_supporting_files[product_id]
    selected_file = next(item for item in supporting.files if item.identity is not None)
    path = scenario.root / selected_file.path
    original = path.read_bytes()
    path.write_bytes(original + b"\nchanged during release review\n")
    try:
        with pytest.raises(ValueError, match="Product supporting files changed during operation"):
            capture.require_current(scenario.root)
    finally:
        path.write_bytes(original)


@pytest.mark.evidence_lint
@pytest.mark.parity_lint
def test_variant_preparation_rejects_product_change_at_final_source_check(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    scenario = build_variant_package(tmp_path)
    root = scenario.root
    selection = scenario.manifest.variants[0]
    product_source = releasing.load_release_repository_capture(root, scenario.manifest)
    product = product_source.repository.product_sources[selection.product]
    product_path = root / product.path
    original_product = product_path.read_bytes()
    portable = read_model(
        root / "build/releases/variant-replay/portable.json",
        ScopedReleasePortableReport,
    ).checks

    def write_synthetic_native(
        _native_root: Path,
        project: ProjectRecord,
        output: Path,
        *_args: object,
        export_only: bool = False,
        **_kwargs: object,
    ) -> None:
        project_id = project.id
        output.mkdir(parents=True)
        filename = "exports.json" if export_only else "summary.json"
        (output / filename).write_text(
            json.dumps({"synthetic_project": project_id}), encoding="utf-8"
        )

    monkeypatch.setattr(
        release_preparation, "run_project_static_pipeline", lambda *_args, **_kwargs: portable
    )
    monkeypatch.setattr(release_preparation, "run_native", write_synthetic_native)
    monkeypatch.setattr(release_preparation, "verify_native", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(release_preparation, "verify_exports", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(release_preparation, "capture_release_bom_population", lambda *_args: None)
    monkeypatch.setattr(
        release_preparation, "verify_board_population_from_source", lambda *_args, **_kwargs: None
    )
    # This regression isolates the final captured-source check from the separate
    # electrical analysis lane. Native and portable artifacts remain synthetic.
    monkeypatch.setattr(electrical_evidence, "required_projects", lambda *_args: ())
    original_require_current = ReleaseRepositoryCapture.require_current

    def make_product_stale_at_final_check(release_id: str) -> None:
        changed = False

        def mutate_then_check(capture: ReleaseRepositoryCapture, source_root: Path) -> None:
            nonlocal changed
            native_outputs_exist = (root / "build/releases" / release_id / "native").is_dir()
            if native_outputs_exist and not changed:
                product_path.write_bytes(original_product + b"\n")
                changed = True
            original_require_current(capture, source_root)

        monkeypatch.setattr(ReleaseRepositoryCapture, "require_current", mutate_then_check)

    cli_id = "cli-stale-variant"
    make_product_stale_at_final_check(cli_id)
    try:
        with (
            patch.object(
                sys,
                "argv",
                [
                    "kicad-tooling-release",
                    "prepare",
                    "--root",
                    str(root),
                    "--variant",
                    f"{selection.product}:{selection.variant}",
                    "--release-id",
                    cli_id,
                    "--cli",
                    "synthetic-kicad-cli",
                ],
            ),
            pytest.raises(SystemExit) as cli_failure,
        ):
            release_cli.main()
    finally:
        product_path.write_bytes(original_product)
    assert cli_failure.value.code == 2
    cli_error = capsys.readouterr().err
    assert "changed during operation" in cli_error, cli_error

    mcp_id = "mcp-stale-variant"
    make_product_stale_at_final_check(mcp_id)

    async def prepare_through_mcp():
        async with Client(
            create_server(root, allow_checks=True, allow_exports=True), mode="legacy"
        ) as client:
            return await client.call_tool(
                "prepare_review_scope",
                {
                    "release_id": mcp_id,
                    "variants": [f"{selection.product}:{selection.variant}"],
                    "runner": "local",
                },
            )

    try:
        with (
            patch(
                "kicad_tooling.hwrepo.mcp_release_workflow.selected_cli",
                return_value="synthetic-kicad-cli",
            ),
        ):
            mcp_result = asyncio.run(prepare_through_mcp())
    finally:
        product_path.write_bytes(original_product)

    assert mcp_result.is_error
    assert "changed during operation" in str(mcp_result.content)
    assert mcp_result.structured_content is None
    failures = []
    for release_id in (cli_id, mcp_id):
        output = root / "build/releases" / release_id
        assert not (output / "manifest.json").exists()
        assert (output / "preparation-failure.json").exists(), cli_error
        receipt = read_model(output / "preparation-failure.json", ReleasePreparationFailureReceipt)
        request = receipt.request
        selected_project_ids = receipt.selected_project_ids
        assert request is not None
        assert selected_project_ids is not None
        assert receipt.failure.startswith(f"ValueError: Product source {product.path} changed")
        assert request.release_id == release_id
        assert request.project_ids == ()
        assert request.variants == (selection,)
        assert request.expected_source_commit in (None, receipt.source.commit)
        candidate = scenario.manifest.model_copy(
            update={"release_id": release_id, "projects": (), "variants": (selection,)}
        )
        expected_scope = releasing.capture_selected_scope(root, candidate, receipt.source)
        assert selected_project_ids == tuple(project.id for project in expected_scope.projects)
        assert receipt.retained_output_inventory_complete
        assert receipt.retained_output_inventory_stable
        failures.append(receipt.failure)
    assert failures[0] == failures[1]
