"""Mapped return pins verify optional native function and electrical type."""

import pytest

from kicad_tooling.hwrepo.pcb_return_identity_models import PcbReturnSchematicIdentity
from kicad_tooling.hwrepo.pcb_return_schematic_checks import pcb_return_schematic_checks
from tests.test_pcb_return_schematic_identity import identity_observed, identity_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize(
    ("function", "kind", "expected"),
    [
        ("RETURN", "passive", "PASS"),
        ("SUPPLY", "passive", "FAIL"),
        ("RETURN", "power_in", "FAIL"),
        (None, "passive", "FAIL"),
    ],
)
def test_return_pin_identity(function: str | None, kind: str, expected: str) -> None:
    spec = identity_spec()
    domain = spec.domains[0]
    identity = PcbReturnSchematicIdentity(
        symbol="Synthetic:Port",
        part_id="PORT-A",
        basis="Synthetic",
        pin_function="RETURN",
        pin_electrical_type="passive",
    )
    endpoint = domain.endpoints[1].model_copy(update={"schematic_identity": identity})
    domain = domain.model_copy(update={"endpoints": (domain.endpoints[0], endpoint)})
    spec = spec.model_copy(update={"domains": (domain,)})
    observed = identity_observed().model_copy(
        update={
            "pin_functions": {"J2.2": function} if function is not None else {},
            "pin_electrical_types": {"J2.2": kind},
        }
    )
    checks = {c.id: c.status for c in pcb_return_schematic_checks(spec, observed)}
    assert checks["pcb-return-paths/return/schematic-identity/J2.1"] == expected
    assert checks["pcb-return-paths/return/schematic/J2.1"] == (
        "PASS" if expected == "PASS" else "NOT_RUN"
    )
