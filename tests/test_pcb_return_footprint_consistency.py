"""One physical component cannot have conflicting return footprints."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from tests.test_pcb_return_schematic_identity import identity_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize("conflict", (False, True))
def test_shared_return_component_footprint(conflict: bool) -> None:
    data = identity_spec().model_dump()
    endpoints = data["domains"][0]["endpoints"]
    endpoints[1].update(
        pad="J1.3",
        schematic_pin="J1.4",
        footprint="Synthetic:Other" if conflict else endpoints[0]["footprint"],
    )
    if conflict:
        with pytest.raises(ValidationError, match="conflict on J1 footprint"):
            PcbReturnPathsAnalysis.model_validate(data)
    else:
        assert PcbReturnPathsAnalysis.model_validate(data).domains
