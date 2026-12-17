"""Native DRC ignored-check inventory must match authored expectations."""

import json
from pathlib import Path

import pytest

from kicad_tooling.hwrepo import pcb_drc_source_evidence as drc_evidence
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import IgnoredChecks, ValidationSummary
from tests.design_lint_fixtures.pcb_signal_path_source import source_bound_fixture

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("reported", (["clearance"], []))
def test_native_ignored_inventory_must_match_authored_contract(
    tmp_path: Path, reported: list[str]
) -> None:
    config, source_hashes, native, *_ = source_bound_fixture(tmp_path)
    config = config.model_copy(
        update={
            "validation": config.validation.model_copy(
                update={"expected_ignored_checks": IgnoredChecks(erc=(), drc=("clearance",))}
            )
        }
    )
    report_path = native / "drc.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report["ignored_checks"] = [{"key": key} for key in reported]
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
    if reported:
        assert drc_evidence.source_bound_drc_evidence(
            tmp_path, config, source_hashes, native
        ).ignored_checks == frozenset({"clearance"})
    else:
        with pytest.raises(ValueError, match="ignored-check inventory differs"):
            drc_evidence.source_bound_drc_evidence(tmp_path, config, source_hashes, native)
