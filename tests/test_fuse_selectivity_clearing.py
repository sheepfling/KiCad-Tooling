"""Synthetic cross-contract consistency for downstream fuse clearing."""

import pytest

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from tests.test_fuse_clearing import clearing
from tests.test_fuse_interrupting import fuse_rating, fuse_spec
from tests.test_fuse_selectivity import selectivity, selectivity_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    "clearing_changes,selectivity_changes,expected",
    [
        ({}, {"maximum_downstream_total_a2s": 20, "minimum_upstream_pre_arcing_a2s": 21}, "PASS"),
        ({}, {}, "FAIL"),
        (
            {"minimum_fault_current_a": 101},
            {"maximum_downstream_total_a2s": 20, "minimum_upstream_pre_arcing_a2s": 21},
            "FAIL",
        ),
        (
            {"maximum_total_clearing_a2s": 21},
            {"maximum_downstream_total_a2s": 22, "minimum_upstream_pre_arcing_a2s": 23},
            "FAIL",
        ),
    ],
)
def test_selectivity_reconciles_downstream_clearing(
    clearing_changes, selectivity_changes, expected
):
    rating = fuse_rating().model_copy(
        update={
            "clearing": clearing().model_copy(update=clearing_changes),
            "selectivity": selectivity().model_copy(update=selectivity_changes),
        }
    )
    checks = component_power_rating_checks(fuse_spec(rating), selectivity_netlist())
    result = next(c for c in checks if c.id.endswith("/fuse-selectivity-clearing-consistency"))
    assert result.status == expected


def test_selectivity_without_clearing_contract_preserves_existing_checks():
    rating = fuse_rating().model_copy(update={"selectivity": selectivity()})
    checks = component_power_rating_checks(fuse_spec(rating), selectivity_netlist())
    assert not any(c.id.endswith("/fuse-selectivity-clearing-consistency") for c in checks)
