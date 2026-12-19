"""Return endpoint identity declarations agree per component."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_return_identity_models import PcbReturnSchematicIdentity
from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from tests.test_pcb_return_schematic_identity import identity_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize(("part", "valid"), [("PORT-A", True), ("PORT-B", False)])
def test_same_component_identity_must_agree(part: str, valid: bool) -> None:
    data = identity_spec().model_dump()
    endpoints = data["domains"][0]["endpoints"]
    endpoints[1].update(pad="J1.3", schematic_pin="J1.4")
    endpoints[1]["schematic_identity"] = PcbReturnSchematicIdentity(
        symbol="Synthetic:Port", part_id=part, basis="Synthetic reviewed pinout"
    ).model_dump()
    if valid:
        assert PcbReturnPathsAnalysis.model_validate(data).domains
    else:
        with pytest.raises(ValidationError, match="identities must agree"):
            PcbReturnPathsAnalysis.model_validate(data)
