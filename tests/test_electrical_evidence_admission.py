"""The retained electrical evidence admission stage returns named source-bound inputs."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.electrical_evidence_admission import (
    ElectricalEvidenceAdmission,
    admit_retained_electrical_evidence,
)
from kicad_tooling.hwrepo.releasing import reference
from tests.electrical_evidence_support import ElectricalEvidenceWorkspace
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401  # pyright: ignore[reportUnusedImport]
)
from tests.electrical_simulation_support import PROJECT

pytestmark = [pytest.mark.evidence_lint, pytest.mark.slow, pytest.mark.template_checkout]


def test_admission_returns_receipt_configuration_and_contract_together(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    workspace = electrical_evidence_workspace
    release_reference = reference(workspace.root, workspace.path)

    admission = admit_retained_electrical_evidence(
        workspace.root,
        release_reference,
        workspace.source,
        PROJECT,
    )

    assert isinstance(admission, ElectricalEvidenceAdmission)
    assert admission.report_receipt.path == workspace.path
    assert admission.report_receipt.sha256 == release_reference.sha256
    assert admission.report_receipt.report.project_id == PROJECT
    assert admission.configuration_sources.config == admission.config
    assert admission.config.project_id == PROJECT
    assert admission.contract == workspace.contract
