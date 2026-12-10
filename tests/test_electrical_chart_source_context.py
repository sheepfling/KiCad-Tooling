"""Chart receipts retain the hash-bound authored requirements they project."""

from __future__ import annotations

import shutil
from pathlib import Path
from types import MappingProxyType
from unittest.mock import patch

import pytest

from kicad_tooling.electrical_charts import format_text
from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.electrical_chart_models import (
    ElectricalChartSourceRequirements,
    ElectricalChartsReport,
)
from kicad_tooling.hwrepo.electrical_charts import build_charts
from kicad_tooling.hwrepo.electrical_report_models import ElectricalAnalysisReport
from kicad_tooling.hwrepo.evidence import digest
from tests.electrical_simulation_support import PROJECT, install_fixture
from tests.support import reference_root

pytestmark = pytest.mark.template_checkout


def test_chart_receipt_preserves_requirements_hash_and_modes(tmp_path: Path) -> None:
    root = (tmp_path / "repository").resolve()
    shutil.copytree(reference_root(), root)
    contract = install_fixture(root)
    source = root / "build/electrical/controller-saved"
    source.mkdir(parents=True)
    requirements_path = source / "requirements.json"

    with patch("kicad_tooling.hwrepo.electrical_charts.simulation_cases", return_value=()):
        for section in ("grounding", "power"):
            for mode in ("required", "pending", "not_applicable"):
                if mode == "required":
                    state = getattr(contract, section)
                elif mode == "pending":
                    state = AnalysisPending(reason=f"Review {section} coverage.")
                else:
                    state = AnalysisNotApplicable(
                        mode="not_applicable", reason=f"No {section} review applies."
                    )
                selected = contract.model_copy(update={section: state})
                write_model(requirements_path, selected)
                analysis = ElectricalAnalysisReport(
                    project_id=PROJECT,
                    status="PASS",
                    run_directory=str(source),
                    artifacts_sha256={"requirements.json": digest(requirements_path)},
                    checks=(),
                )
                write_model(source / "electrical.json", analysis)

                receipt = build_charts(
                    root,
                    source,
                    Path("build/electrical-charts") / f"{section}-{mode}",
                )

                context = ElectricalChartSourceRequirements(
                    requirements_sha256=digest(requirements_path),
                    grounding_mode=selected.grounding.mode,
                    power_mode=selected.power.mode,
                )
                assert receipt.source_requirements == context
                assert isinstance(receipt.artifacts_sha256, MappingProxyType)
                assert receipt.model_dump(mode="json")["artifacts_sha256"] == dict(
                    receipt.artifacts_sha256
                )
                saved_analysis = read_model(source / "electrical.json", ElectricalAnalysisReport)
                assert (
                    saved_analysis.artifacts_sha256["requirements.json"]
                    == context.requirements_sha256
                )
                csv_name = f"{section}.csv"
                assert (Path(receipt.run_directory) / csv_name).is_file() == (mode == "required")
                assert f"{section.title()} requirement: {mode}" in format_text(receipt)
                saved = read_model(
                    Path(receipt.run_directory) / "charts.json", ElectricalChartsReport
                )
                assert saved.source_requirements == context

    legacy = receipt.model_dump(mode="python")
    legacy.pop("source_requirements")
    assert ElectricalChartsReport.model_validate(legacy).source_requirements is None
