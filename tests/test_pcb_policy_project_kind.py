"""PCB policy configuration requires an authoritative PCB project."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_required_fitted_reference_models import (
    PcbRequiredFittedReference,
    PcbRequiredFittedReferenceMap,
)
from kicad_tooling.hwrepo.pcb_track_width_models import PcbTrackWidthMinimumMap
from kicad_tooling.hwrepo.pcb_via_under_body_models import PcbViaUnderBodyConfig
from kicad_tooling.hwrepo.project_models import (
    IgnoredChecks,
    ProjectKind,
    ProjectTestContract,
    SchematicValidationContract,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


@pytest.mark.parametrize(
    "policy",
    (
        DesignLintPolicy(pcb_via_under_body=PcbViaUnderBodyConfig()),
        DesignLintPolicy(
            pcb_track_width_minimum_map=PcbTrackWidthMinimumMap(
                basis="Synthetic", minimum_track_width_nm=250_000
            )
        ),
        DesignLintPolicy(
            pcb_required_fitted_reference_map=PcbRequiredFittedReferenceMap(
                basis="Synthetic",
                requirements=(
                    PcbRequiredFittedReference(
                        reference="U1", footprint="Synthetic:Part", basis="Synthetic"
                    ),
                ),
            )
        ),
    ),
)
def test_schematic_rejects_pcb_scopes(policy: DesignLintPolicy) -> None:
    with pytest.raises(ValidationError, match="authoritative PCB"):
        ProjectTestContract(
            validation=SchematicValidationContract(
                kind=ProjectKind.SCHEMATIC, expected_ignored_checks=IgnoredChecks(erc=(), drc=())
            ),
            design_lint=policy,
        )
