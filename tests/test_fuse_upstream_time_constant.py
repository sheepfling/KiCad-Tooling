"""Series-fuse selectivity requires both DC interrupting scopes."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.fuse_interrupting_models import FuseDcTimeConstantScope
from tests.test_fuse_interrupting import fuse_rating, fuse_spec
from tests.test_fuse_selectivity import selectivity, selectivity_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("upstream,expected", ((None, "FAIL"), (0.004, "FAIL"), (0.005, "PASS")))
def test_upstream_dc_rating_covers_circuit(upstream: float | None, expected: str) -> None:
    spec = selectivity().model_copy(
        update={
            "upstream_rated_maximum_time_constant_s": upstream,
            "upstream_time_constant_basis": "Synthetic upstream rating" if upstream else None,
        }
    )
    rating = fuse_rating().model_copy(
        update={
            "selectivity": spec,
            "dc_time_constant": FuseDcTimeConstantScope(
                maximum_circuit_time_constant_s=0.005,
                rated_maximum_time_constant_s=0.006,
                basis="Synthetic circuit and downstream rating",
            ),
        }
    )
    checks = component_power_rating_checks(fuse_spec(rating), selectivity_netlist())
    assert next(c for c in checks if c.id.endswith("/fuse-selectivity-scope")).status == expected
    assert next(c for c in checks if c.id.endswith("/fuse-selectivity-energy")).status == (
        "PASS" if expected == "PASS" else "NOT_APPLICABLE"
    )


def test_upstream_dc_rating_requires_basis_and_dc_kind() -> None:
    for change in (
        {"upstream_rated_maximum_time_constant_s": 0.005},
        {
            "upstream_rated_maximum_time_constant_s": 0.005,
            "upstream_time_constant_basis": "Synthetic rating",
            "upstream_rated_circuit_kind": "AC",
        },
    ):
        with pytest.raises(ValidationError, match="time.constant"):
            type(selectivity()).model_validate(selectivity().model_dump() | change)
