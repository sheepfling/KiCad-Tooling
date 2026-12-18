"""Project configuration for pinned native PCB return fixtures."""

from kicad_tooling.hwrepo.project_models import (
    ComponentIdentity,
    IgnoredChecks,
    PcbValidationContract,
    ProjectConfig,
    ProjectKind,
)
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES


def native_pcb_return_config(version: str, project: str) -> ProjectConfig:
    return ProjectConfig(
        schema_version="1",
        kind=ProjectKind.PCB,
        assurance_profile="training",
        not_for_manufacture=True,
        project_id="synthetic",
        component_identity=ComponentIdentity(required=False, part_ids=()),
        toolchain_id=f"kicad-{version}",
        kicad_version=version,
        image=PINNED_NATIVE_KICAD_IMAGES[version],
        project=project,
        source_roots=("kicad",),
        required_inputs=("kicad/board.kicad_pcb",),
        validation=PcbValidationContract(
            kind=ProjectKind.PCB,
            components={},
            nets={},
            expected_ignored_checks=IgnoredChecks(erc=(), drc=()),
        ),
    )
