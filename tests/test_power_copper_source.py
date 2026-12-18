"""Power copper contracts require an authoritative PCB at admission."""

import pytest

from kicad_tooling.hwrepo.power_connectivity_copper import validate_direct_power_copper_source
from tests.electrical_parity_support import (
    ElectricalParityHarness,
    parity_harness,  # noqa: F401  # pyright: ignore[reportUnusedImport]
)
from tests.electrical_power_connectivity_support import power_connectivity_requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint, pytest.mark.pcb_lint]


def test_direct_copper_requires_pcb_source() -> None:
    spec = power_connectivity_requirement()
    enabled = spec.model_copy(
        update={"rails": (spec.rails[0].model_copy(update={"require_pcb_copper": True}),)}
    )
    validate_direct_power_copper_source(spec, authoritative_pcb=False)
    validate_direct_power_copper_source(enabled, authoritative_pcb=True)
    with pytest.raises(ValueError, match="authoritative PCB"):
        validate_direct_power_copper_source(enabled, authoritative_pcb=False)


@pytest.mark.template_checkout
@pytest.mark.slow
def test_direct_copper_rejected_on_schematic_load_and_edit(
    parity: ElectricalParityHarness,
) -> None:
    from kicad_tooling.hwrepo.contracts import read_model, write_model
    from kicad_tooling.hwrepo.electrical import load_analysis, selected_config
    from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
    from kicad_tooling.hwrepo.evidence import digest
    from kicad_tooling.hwrepo.project_models import ProjectKind, ProjectManifest
    from kicad_tooling.hwrepo.project_source_access import preview_project_edit
    from tests.electrical_simulation_support import ISLAND, PROJECT

    parity.configured()
    config = selected_config(parity.root, PROJECT)
    sidecar = parity.root / ISLAND / "tests/electrical.json"
    contract = read_model(sidecar, ElectricalAnalysisContract)
    spec = power_connectivity_requirement()
    enabled = spec.model_copy(
        update={"rails": (spec.rails[0].model_copy(update={"require_pcb_copper": True}),)}
    )
    write_model(sidecar, contract.model_copy(update={"power_connectivity": enabled}))
    schematic = config.model_copy(update={"kind": ProjectKind.SCHEMATIC})
    with pytest.raises(ValueError, match="authoritative PCB"):
        load_analysis(parity.root, schematic)
    manifest_path = parity.root / ISLAND / "project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(manifest_path, manifest.model_copy(update={"kind": ProjectKind.SCHEMATIC}))
    text = sidecar.read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="authoritative PCB"):
        preview_project_edit(
            parity.root, PROJECT, "tests/electrical.json", digest(sidecar), text, text + " "
        )
