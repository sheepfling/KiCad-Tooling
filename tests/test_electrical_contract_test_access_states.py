"""Electrical contract test-access absence states remain visible to policy checks."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.electrical import pending_sections
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from kicad_tooling.hwrepo.electrical_evidence_contract_checks import (
    retained_test_access_checks,
)
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.pcb_test_access_models import (
    ExcludedTestAccess,
    PcbAccessAnalysis,
)
from kicad_tooling.hwrepo.pcb_test_access_models import (
    TestAccessAnalysis as AccessRequirement,
)
from kicad_tooling.hwrepo.project_models import (
    ComponentIdentity,
    IgnoredChecks,
    PcbOnlyValidationContract,
    ProjectConfig,
    ProjectKind,
)

pytestmark = pytest.mark.evidence_lint


def _contract(
    test_access: AccessRequirement | AnalysisNotApplicable | AnalysisPending | None,
) -> ElectricalAnalysisContract:
    not_applicable = AnalysisNotApplicable(
        mode="not_applicable", reason="Synthetic test scope is not applicable"
    )
    return ElectricalAnalysisContract(
        project_id="synthetic-board",
        ngspice_version="UNREVIEWED",
        grounding=not_applicable,
        pcb_return_paths=not_applicable,
        power=not_applicable,
        high_frequency=not_applicable,
        test_access=test_access,
    )


def _required_test_access(
    pcb_accessibility: PcbAccessAnalysis | AnalysisNotApplicable | AnalysisPending,
) -> AccessRequirement:
    return AccessRequirement(
        basis="Synthetic service access scope",
        decisions=(
            ExcludedTestAccess(
                mode="not_required",
                id="no-routine-probe",
                basis="Synthetic process review",
                net="HV_OUT",
                reason="No routine probe point is approved",
            ),
        ),
        pcb_accessibility=pcb_accessibility,
    )


def _project_config() -> ProjectConfig:
    return ProjectConfig(
        schema_version="1",
        kind=ProjectKind.PCB_ONLY,
        assurance_profile="training",
        not_for_manufacture=True,
        project_id="synthetic-board",
        component_identity=ComponentIdentity(required=False, part_ids=()),
        toolchain_id="kicad-10.0.0",
        kicad_version="10.0.0",
        image="example.invalid/kicad:10.0.0",
        project="projects/synthetic/board.kicad_pro",
        source_roots=("projects/synthetic",),
        required_inputs=("projects/synthetic/board.kicad_pro",),
        validation=PcbOnlyValidationContract(
            kind=ProjectKind.PCB_ONLY,
            expected_ignored_checks=IgnoredChecks(erc=(), drc=()),
        ),
    )


@pytest.mark.parametrize(
    ("test_access", "expected"),
    (
        (None, ("test_access",)),
        (
            AnalysisPending(mode="pending", reason="Complete the authored test-access review"),
            ("test_access",),
        ),
        (
            AnalysisNotApplicable(mode="not_applicable", reason="No test-access scope"),
            (),
        ),
    ),
)
def test_pending_sections_routes_top_level_test_access_mode(
    test_access: AccessRequirement | AnalysisNotApplicable | AnalysisPending | None,
    expected: tuple[str, ...],
) -> None:
    assert pending_sections(_contract(test_access)) == expected


@pytest.mark.parametrize(
    ("pcb_accessibility", "expected"),
    (
        (
            AnalysisPending(mode="pending", reason="Review board pad access"),
            ("test_access.pcb_accessibility",),
        ),
        (
            AnalysisNotApplicable(mode="not_applicable", reason="No PCB access stage"),
            (),
        ),
        (PcbAccessAnalysis(basis="Synthetic placed-pad review"), ()),
    ),
)
def test_pending_sections_routes_nested_pcb_accessibility_mode(
    pcb_accessibility: PcbAccessAnalysis | AnalysisNotApplicable | AnalysisPending,
    expected: tuple[str, ...],
) -> None:
    assert pending_sections(_contract(_required_test_access(pcb_accessibility))) == expected


def test_retained_evidence_replay_routes_pending_and_not_applicable_modes() -> None:
    with pytest.raises(ValueError, match="Test-access requirements remain pending"):
        retained_test_access_checks(
            config=_project_config(),
            test_access=AnalysisPending(mode="pending", reason="Review test access"),
            netlist=None,
            access_probe_requests=None,
            access_probe_snapshot=None,
        )

    checks = retained_test_access_checks(
        config=_project_config(),
        test_access=AnalysisNotApplicable(mode="not_applicable", reason="No access stage"),
        netlist=None,
        access_probe_requests=None,
        access_probe_snapshot=None,
    )
    assert tuple(check.status for check in checks) == ("NOT_APPLICABLE", "NOT_APPLICABLE")


def test_retained_evidence_replay_keeps_nested_pending_state_visible() -> None:
    with pytest.raises(ValueError, match="PCB test-access requirements remain pending"):
        retained_test_access_checks(
            config=_project_config(),
            test_access=_required_test_access(
                AnalysisPending(mode="pending", reason="Review board access")
            ),
            netlist=NetlistContract(components={}, nets={}),
            access_probe_requests=None,
            access_probe_snapshot=None,
        )
